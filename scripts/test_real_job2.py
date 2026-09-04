"""Real E2E via parser+validator+jobservice."""
from src.config.settings import load_settings
from src.repositories.database import get_session_factory, init_db
from src.services.parser import parse_file
from src.services.validator import ImportValidator

settings = load_settings()
init_db(settings)
factory = get_session_factory(settings)
import time, uuid

csv_bytes = b'phone_number,message,send_at\n089527502815,"Halo Alif - Tes WA-Bulk JOB real via OpenWA v0.23.3. WA-Bulk berhasil!",""\n'

parsed = parse_file("test.csv", csv_bytes)
print("parsed rows", parsed.row_count, parsed.headers, parsed.rows[:1])

validator = ImportValidator(settings)
job_uuid = str(uuid.uuid4())
summary = validator.validate(parsed, job_uuid=job_uuid)
print(f"valid={summary.valid_count} invalid={summary.invalid_count} scheduled={summary.scheduled_count} ad_hoc={summary.ad_hoc_count}")
print("errors", summary.errors)
for nr in summary.normalized_rows:
    print("norm", nr.phone_number, nr.message[:40], nr.send_at)

from src.services.job_service import JobService
with factory() as session:
    svc = JobService(session, settings)
    job = svc.create_job("Test real kirim 089527502815", summary, job_uuid=job_uuid)
    session.commit()
    print(f"JOB id={job.id} uuid={job.job_uuid} status={job.status} total={job.total_recipients}")

print("Waiting 20s for worker...")
time.sleep(20)

with factory() as session:
    from src.repositories.repositories import JobRepository
    from src.domain.models import Job, RecipientMessage, WebhookDelivery
    from sqlalchemy import select
    jr = JobRepository(session)
    job = session.execute(select(Job).where(Job.job_uuid==job_uuid)).scalars().first()
    if job:
        print(f"TARGET {job.job_uuid} status={job.status} total={job.total_recipients}")
        recs = jr.list_recipients(job.id)
        for r in recs:
            print(f" REC {r.phone_number} status={r.status} provider_id={r.provider_message_id} error={r.last_error} attempts={r.attempt_count}")
        deliveries = session.execute(select(WebhookDelivery).order_by(WebhookDelivery.id.desc()).limit(5)).scalars().all()
        print(f"webhooks recent {len(deliveries)}")
        for d in deliveries:
            print(f"  webhook {d.event_type} rid={d.recipient_id} raw={str(d.raw_payload)[:100]}")
    else:
        print("job not found uuid", job_uuid)
