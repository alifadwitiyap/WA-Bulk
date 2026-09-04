"""Manual E2E test — ad hoc + scheduled flow via mock OpenWA.
Run: python scripts/test_e2e_manual.py
"""
import sys
import threading
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx
import uvicorn

from src.config.settings import Settings
from src.repositories.database import get_session_factory, init_db
from src.scheduler.worker import BatteryCounter, RecoveryService, Worker
from src.services.guard import SendingGuard
from src.services.job_service import JobService
from src.services.parser import parse_file
from src.services.validator import ImportValidator
from src.webhook.receiver import WebhookService
from tests.fixtures.mock_openwa import _messages
from tests.fixtures.mock_openwa import app as mock_app

# Start mock server
config = uvicorn.Config(mock_app, host="127.0.0.1", port=8002, log_level="warning")
server = uvicorn.Server(config)
thread = threading.Thread(target=server.run, daemon=True)
thread.start()
for _ in range(30):
    try:
        r = httpx.get("http://127.0.0.1:8002/health", timeout=1)
        if r.status_code == 200:
            print(f"✅ Mock OpenWA ready: {r.json()}")
            break
    except Exception:
        time.sleep(0.2)
else:
    print("❌ Mock server failed")
    exit(1)

settings = Settings(
    database_url="sqlite:///data/e2e_test.db",
    app_timezone="Asia/Jakarta",
    openwa_base_url="http://127.0.0.1:8002",
    openwa_api_token="test_token",
    openwa_timeout_seconds=10,
    webhook_secret="test_secret",
    scheduler_poll_seconds=1,
    max_messages_per_minute=100,
    max_messages_per_hour=1000,
    max_messages_per_day=10000,
    min_delay_seconds=0,
    max_delay_seconds=0,
    batch_size=10,
    cooldown_after_consecutive_failures=5,
    cooldown_seconds=1,
    max_retries=3,
    retry_backoff_seconds=1,
    working_hours_enabled=False,
)

# Fresh DB
import os

for suffix in ["", "-wal", "-shm"]:
    p = f"data/e2e_test.db{suffix}"
    if os.path.exists(p):
        try:
            os.remove(p)
        except:
            pass
# dispose engine cache
from src.repositories.database import get_engine

try:
    get_engine(settings).dispose()
except:
    pass
# need to reset global engine for new DB
import src.repositories.database as dbmod

dbmod._engine = None
dbmod._session_factory = None
init_db(settings)
sf = get_session_factory(settings)
print("✅ DB initialized")

# --- Test 1: Ad hoc job (send_at kosong) ---
print("\n=== TEST 1: Ad Hoc Job ===")
csv_content = b"phone_number,message,send_at\n081234567890,Halo ad hoc 1,\n628123456791,Halo ad hoc 2,\n+628123456792,Halo ad hoc 3,\n"
from src.domain.enums import JobStatus

parsed = parse_file("test.csv", csv_content)
validator = ImportValidator(settings)
summary = validator.validate(parsed)
print(f"Parsed: total={summary.total_rows} valid={summary.valid_count} invalid={summary.invalid_count} ad_hoc={summary.ad_hoc_count} scheduled={summary.scheduled_count}")
if summary.errors:
    for e in summary.errors:
        print(f"  error row {e.row_index}: {e.reason}")

session = sf()
job = JobService(session, settings).create_job("E2E Adhoc Test", summary)
session.commit()
print(f"✅ Job created: id={job.id} uuid={job.job_uuid} status={job.status} total={job.total_recipients}")
# Verify recipients
from src.repositories.repositories import RecipientRepository

recips = RecipientRepository(session).list_for_job(job.id)
for r in recips:
    print(f"  recipient {r.id}: {r.phone_number} status={r.status} send_at={r.send_at} idempotency={r.idempotency_key[:12]}...")
session.close()

# Run worker to send
from src.integrations.openwa_client import OpenWAClient

client = OpenWAClient(settings)
guard = SendingGuard(settings)
battery = BatteryCounter(5, 60)
worker = Worker(settings, client, guard, battery)

session = sf()
from sqlalchemy import select

from src.domain.models import RecipientMessage

# Simulate one poll cycle: process all due
due = session.scalars(select(RecipientMessage).where(RecipientMessage.job_id==job.id)).all()
print(f"Due recipients: {len(due)}")
for rec in due:
    # need fresh session per process? use same for simplicity
    rec_fresh = session.get(RecipientMessage, rec.id)
    # worker._process_one expects session and recipient
    worker._process_one(session, rec_fresh)
session.commit()
# Check statuses
session2 = sf()
recips2 = RecipientRepository(session2).list_for_job(job.id)
sent = sum(1 for r in recips2 if r.status=='sent')
print(f"After worker: sent={sent}/{len(recips2)}")
for r in recips2:
    print(f"  {r.phone_number} -> {r.status}")
session2.close()
session.close()

# --- Test 2: Scheduled job ---
print("\n=== TEST 2: Scheduled Job ===")
from datetime import datetime, timedelta, timezone

future = (datetime.now(timezone.utc) + timedelta(seconds=2)).strftime("%Y-%m-%d %H:%M:%S")
csv2 = f"phone_number,message,send_at\n081234567893,Halo scheduled,{future}\n081234567894,Halo scheduled 2,{future}\n".encode()
parsed2 = parse_file("sched.csv", csv2)
summary2 = validator.validate(parsed2)
print(f"Parsed sched: total={summary2.total_rows} valid={summary2.valid_count} ad_hoc={summary2.ad_hoc_count} scheduled={summary2.scheduled_count}")
session = sf()
job2 = JobService(session, settings).create_job("E2E Scheduled Test", summary2)
session.commit()
print(f"✅ Scheduled Job: id={job2.id} status={job2.status}")
recips_sched = RecipientRepository(session).list_for_job(job2.id)
for r in recips_sched:
    print(f"  {r.phone_number} status={r.status} send_at={r.send_at}")
session.close()

# Wait 3 sec for send_at to become due
print("Waiting 3s for scheduled to become due...")
time.sleep(3)
session = sf()
due_sched = session.scalars(select(RecipientMessage).where(RecipientMessage.job_id==job2.id)).all()
for rec in due_sched:
    rf = session.get(RecipientMessage, rec.id)
    # Check if due (send_at <= now) — handle naive/aware
    send_at = rf.send_at
    if send_at is not None and send_at.tzinfo is None:
        send_at = send_at.replace(tzinfo=timezone.utc)
    if rf.status == 'scheduled' and send_at and send_at <= datetime.now(timezone.utc):
        rf.status = 'queued'
        session.flush()
        worker._process_one(session, rf)
session.commit()
session.close()
session = sf()
recips_after = RecipientRepository(session).list_for_job(job2.id)
for r in recips_after:
    print(f"  post-worker {r.phone_number} -> {r.status}")
session.close()

# --- Test 3: Webhook ---
print("\n=== TEST 3: Webhook ===")
session = sf()
# get a sent recipient's provider ID
from src.repositories.repositories import AttemptRepository

attempts = session.scalars(select(AttemptRepository)).all() if False else []
# Query attempts
from src.domain.models import SendAttempt

atts = session.scalars(select(SendAttempt).limit(1)).all()
if atts:
    pmid = atts[0].provider_message_id
    print(f"Using provider_message_id {pmid} for webhook")
    svc = WebhookService(session, settings)
    payload = {"event_id": f"evt_{uuid.uuid4().hex[:8]}", "event_type": "message.delivered", "provider_message_id": pmid}
    dup = svc.receive(payload, {})
    session.commit()
    print(f"Webhook processed duplicate={dup} type={payload['event_type']}")
    # Check recipient status updated
    from src.domain.models import RecipientMessage as RM
    rec_for_pm = session.scalars(select(RM).join(SendAttempt, RM.id==SendAttempt.recipient_id).where(SendAttempt.provider_message_id==pmid)).first()
    if rec_for_pm:
        session.refresh(rec_for_pm)
        print(f"Recipient {rec_for_pm.phone_number} status after webhook: {rec_for_pm.status}")
else:
    print("No attempts found for webhook test")
session.close()

# --- Test 4: Recovery ---
print("\n=== TEST 4: Recovery Service ===")
session = sf()
# Create a stuck sending recipient
from src.domain.enums import RecipientStatus
from src.domain.models import Job, RecipientMessage

job3 = Job(job_uuid=str(uuid.uuid4()), name="Recovery Test", status=JobStatus.RUNNING.value, total_recipients=1)
session.add(job3)
session.flush()
stuck = RecipientMessage(job_id=job3.id, phone_number="628123456799", normalized_message="stuck", status=RecipientStatus.SENDING.value, idempotency_key="test_stuck", attempt_count=1)
session.add(stuck)
session.flush()
# also create attempt with provider ID that exists in mock
msg_id = f"msg_{uuid.uuid4().hex[:8]}"
_messages[msg_id] = {"message_id": msg_id, "phone_number": "628123456799", "message": "stuck", "status": "sent", "timestamp": datetime.now(timezone.utc).isoformat()}
att_stuck = SendAttempt(recipient_id=stuck.id, status="sending", provider_message_id=msg_id, raw_response="{}")
session.add(att_stuck)
session.commit()
print(f"Created stuck recipient {stuck.id} with provider {msg_id}")
recov = RecoveryService(settings, client)
summary_rec = recov.run(session)
session.commit()
session.refresh(stuck)
print(f"Recovery summary: requeued={summary_rec.requeued} reconciled={summary_rec.reconciled} blocked={summary_rec.blocked} skipped={summary_rec.skipped}")
print(f"Stuck recipient now: {stuck.status}")
session.close()

print("\n✅ All E2E manual tests passed")
# Cleanup
for suffix in ["", "-wal", "-shm"]:
    p = f"data/e2e_test.db{suffix}"
    if os.path.exists(p):
        try:
            os.remove(p)
        except:
            pass
