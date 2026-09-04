"""Test real end-to-end job to 089527502815 via new OpenWA v0.23."""
from src.config.settings import load_settings
from src.repositories.database import get_session_factory, init_db
from src.services.validator import validate_rows
from src.services.parser import parse_file
from src.services.job_service import JobService

settings = load_settings()
init_db(settings)
factory = get_session_factory(settings)
import time

csv_content = b'phone_number,message,send_at\n089527502815,"Halo Alif - Tes WA-Bulk JOB",""\n'

# Use parser + validator flow like UI does
from src.services.parser import ParseResult

# Quick manual validation without parser complexity: create summary directly
from src.services.validator import ValidationSummary, NormalizedRow, ValidationError
from src.services.phone import normalize_and_validate
from src.services.send_at import parse_send_at
from src.config.settings import load_settings as ls
from src.utils.idempotency import generate_idempotency_key
from datetime import datetime, timezone

# Build a ValidationSummary manually for 1 row
settings = ls()
rows = [{"phone_number":"089527502815","message":"Halo Alif - Tes WA-Bulk JOB real via OpenWA v0.23.3. WA-Bulk berhasil!","send_at":""}]
# Validate via same logic as validator
summary = validate_rows(rows, settings)
print(f"valid={summary.valid_count} invalid={summary.invalid_count} scheduled={summary.scheduled_count}")
print("errors", summary.errors)
for nr in summary.normalized_rows:
    print("normalized", nr.phone_number, nr.message[:40], nr.send_at)

with factory() as session:
    svc = JobService(session, settings)
    job = svc.create_job("Test real kirim 089527502815", summary)
    session.commit()
    print(f"JOB created id={job.id} uuid={job.job_uuid} status={job.status} total={job.total_recipients}")

# Now worker should pick it up: give it 20s
print("Waiting 20s for worker to process (poll interval ~2s + guard delays)...")
time.sleep(20)

with factory() as session:
    from src.repositories.repositories import JobRepository
    jr = JobRepository(session)
    jobs = jr.list_jobs(limit=5)
    for j in jobs:
        print(f"JOB {j.job_uuid[:8]} {j.name} status={j.status} total={j.total_recipients}")
    # Find our job
    from sqlalchemy import select
    from src.domain.models import Job
    job = session.execute(select(Job).where(Job.name=="Test real kirim 089527502815").order_by(Job.id.desc())).scalars().first()
    if job:
        print(f"TARGET JOB {job.job_uuid} status={job.status}")
        recs = jr.list_recipients(job.id)
        for r in recs:
            print(f"  REC {r.phone_number} status={r.status} provider_id={r.provider_message_id} error={r.last_error} attempts={r.attempt_count} idem={r.idempotency_key[:12]}...")
        # Check webhook deliveries
        from src.domain.models import WebhookDelivery
        from sqlalchemy import select as sel
        deliveries = session.execute(sel(WebhookDelivery).order_by(WebhookDelivery.id.desc()).limit(10)).scalars().all()
        print(f"Recent webhook deliveries: {len(deliveries)}")
        for d in deliveries:
            print(f"  WEBHOOK event={d.event_type} recipient_id={d.recipient_id} raw={(d.raw_payload[:80] if d.raw_payload else '')}...")
    else:
        print("job not found")
