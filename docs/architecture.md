# WA-Bulk Architecture Document

**Status:** Draft
**Last Updated:** 2026-08-29
**Version:** 0.1.0

---

## 1. High-Level Component Diagram

```mermaid
graph TB
    subgraph "User Interface"
        UI[Streamlit Dashboard :8501]
    end
    
    subgraph "Application Services"
        API[Job Service]
        VAL[Import Validator]
        GUARD[Sending Guard]
        WH[Working Hours]
    end
    
    subgraph "Background Workers"
        SCHED[Scheduler :poll]
        WORKER[Worker :send]
        RECOV[Recovery Service :startup]
        WHS[Webhook Server :8502]
    end
    
    subgraph "Data Layer"
        DB[(SQLite WAL\nwa_bulk.db)]
    end
    
    subgraph "External Integrations"
        OWA[OpenWA Container :8000]
    end
    
    UI --> API
    UI --> VAL
    UI --> DB
    
    SCHED --> WORKER
    WORKER --> GUARD
    WORKER --> OWA
    WORKER --> DB
    RECOV --> OWA
    RECOV --> DB
    WHS --> DB
    WHS --> OWA
    
    GUARD --> WH
    API --> DB
    VAL --> DB
```

---

## 2. Data Flow

### 2.1 Upload & Job Creation Flow

```text
User uploads Excel/CSV
        │
        ▼
┌───────────────────┐
│  Parser Service   │  (openpyxl / pandas)
│  - Read file      │
│  - Extract rows   │
└─────────┬─────────┘
          │
          ▼
┌───────────────────┐
│ Import Validator  │
│ - Normalize phone │
│ - Validate msg    │
│ - Parse send_at   │
│ - Dedup           │
└─────────┬─────────┘
          │
          ▼
    Validation Summary
    (valid/invalid/ad-hoc/scheduled)
          │
          ▼
    User confirms: "Create Job"
          │
          ▼
┌───────────────────┐
│   Job Service     │
│ - Create Job      │
│ - Bulk insert     │
│   RecipientMsg    │
│ - Audit log       │
└───────────────────┘
```

### 2.2 Sending Flow (Ad-Hoc)

```text
Scheduler polls (every 15s)
        │
        ▼
┌───────────────────┐
│  RecipientRepo    │
│  .due_recipients()│  status IN (queued, scheduled)
│  AND send_at <=   │  now
└─────────┬─────────┘
          │
          ▼
    For each recipient:
          │
          ▼
┌───────────────────┐
│  Reserve Attempt  │  UPDATE ... SET status='sending'
│  (atomic)         │  WHERE status IN ('queued','scheduled')
└─────────┬─────────┘
          │
          ▼
    Guard: wait_for_slot()  ──► Rate limit (sliding window)
          │
          ▼
    Guard: random_delay()   ──► 5-15s jitter
          │
          ▼
    OpenWAClient.send_text()
          │
          ▼
    Record SendAttempt
    Update recipient status
    Update Job counters
```

### 2.3 Scheduled Message Flow

```text
Job created with send_at
        │
        ▼
Job status = 'draft'
Recipients status = 'scheduled'
        │
        ▼
Scheduler polls
        │
        ▼
send_at <= now AND within working hours?
        │
        ├─ No ──► Keep 'scheduled'
        │
        └─ Yes ──► status → 'queued' → normal sending flow
```

### 2.4 Webhook / Status Reconciliation Flow

```text
OpenWA sends webhook
        │
        ▼
Webhook Server (:8502)
        │
        ▼
Validate signature (HMAC-SHA256)
        │
        ▼
WebhookService.receive()
        │
        ▼
Find recipient by provider_message_id
        │
        ▼
Map event_type → recipient status
        │
        ▼
Idempotent update (skip if terminal)
```

---

## 3. State Machines

### 3.1 Job Status

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create job\n(with scheduled items)
    [*] --> QUEUED: Create job\n(all ad-hoc)
    
    DRAFT --> QUEUED: First item due
    QUEUED --> RUNNING: Worker picks up
    RUNNING --> QUEUED: All current done
    RUNNING --> PAUSED: User pause / guard block
    PAUSED --> QUEUED: User resume
    QUEUED --> BLOCKED: OpenWA unhealthy / auth fail
    BLOCKED --> QUEUED: OpenWA healthy again
    RUNNING --> COMPLETED: All recipients terminal\n(no errors)
    RUNNING --> COMPLETED_WITH_ERRORS: All terminal\n(some failed/invalid)
    QUEUED --> CANCELLED: User cancel
    RUNNING --> CANCELLED: User cancel
    PAUSED --> CANCELLED: User cancel
    BLOCKED --> CANCELLED: User cancel
```

### 3.2 Recipient/Message Status

```mermaid
stateDiagram-v2
    [*] --> PENDING: Created
    PENDING --> SCHEDULED: send_at set
    PENDING --> QUEUED: send_at null/now
    SCHEDULED --> QUEUED: send_at reached\n& within working hours
    QUEUED --> SENDING: Worker reserves
    SENDING --> SENT: OpenWA success
    SENT --> DELIVERED: Webhook event
    DELIVERED --> READ: Webhook event
    SENDING --> FAILED: Non-retryable error\nor max retries
    QUEUED --> FAILED: Validation error
    QUEUED --> PAUSED: User pause / guard
    PAUSED --> QUEUED: User resume
    [*] --> INVALID: Validation fail
    FAILED --> QUEUED: User retry (explicit)
    QUEUED --> CANCELLED: User cancel job
    SENDING --> UNKNOWN: Timeout / uncertain
    UNKNOWN --> QUEUED: Reconciliation
    UNKNOWN --> SENT: Reconciliation success
```

---

## 4. Database Schema (Logical)

### Tables

| Table | Purpose | Key Columns |
|-------|---------|-------------|
| `jobs` | Job metadata & aggregate counters | `id`, `job_uuid`, `name`, `status`, `total_recipients`, `sent_count`, `failed_count`, `invalid_count`, `consecutive_failures`, `cooldown_until` |
| `recipient_messages` | Per-recipient message & status | `id`, `job_id`, `phone_number`, `normalized_message`, `send_at`, `status`, `idempotency_key`, `attempt_count`, `last_error_category` |
| `send_attempts` | Individual send attempts | `id`, `recipient_id`, `status`, `error_category`, `error_message`, `provider_message_id`, `raw_response` |
| `webhook_events` | Raw webhook events for audit | `id`, `event_id`, `event_type`, `provider_message_id`, `recipient_id`, `job_id`, `payload`, `processed` |
| `app_config` | Runtime configuration | `id`, `config_key`, `config_value`, `is_secret` |
| `audit_logs` | Audit trail | `id`, `action`, `entity_type`, `entity_id`, `user`, `changes` |

### Key Indexes

- `jobs.job_uuid` (unique)
- `jobs.status`
- `recipient_messages.job_id`
- `recipient_messages.status`
- `recipient_messages.idempotency_key` (unique)
- `recipient_messages.status + send_at` (composite)
- `send_attempts.recipient_id`
- `send_attempts.provider_message_id`
- `webhook_events.event_id`
- `webhook_events.provider_message_id`
- `audit_logs.entity_type + entity_id` (composite)

---

## 5. Configuration Management

### Sources (Priority Order)

1. **Database (AppConfig table)** — Runtime overrides, hot-reloadable
2. **Environment Variables (.env)** — Secrets, deployment config
3. **Settings Defaults** — Fallback values in `Settings` class

### Categories

| Category | Keys | Persisted In |
|----------|------|--------------|
| App | `app_env`, `app_timezone`, `database_url`, `log_level` | .env |
| OpenWA | `openwa_base_url`, `openwa_api_token`, `openwa_timeout_seconds` | .env (token), DB (url) |
| Webhook | `webhook_secret`, `webhook_public_url` | .env |
| Scheduler | `scheduler_poll_seconds` | DB |
| Guard | `max_messages_per_minute/hour/day`, `min/max_delay_seconds`, `batch_size`, `cooldown_after_consecutive_failures`, `cooldown_seconds`, `max_retries`, `retry_backoff_seconds` | DB |
| Working Hours | `working_hours_enabled`, `working_hours_start/end`, `working_days` | DB |
| Kill Switch | `kill_switch_enabled` | DB |

---

## 6. Concurrency & Idempotency

### Worker Concurrency

- **Single worker process** (recommended for MVP)
- Multiple workers possible via `reserve_attempt()` optimistic locking
- Rate limiter is in-memory per process (not distributed)

### Idempotency Guarantees

| Level | Mechanism |
|-------|-----------|
| Import | `idempotency_key = SHA256(job_uuid + phone + message + send_at)` |
| Send | `reserve_attempt()` atomic UPDATE (queued/scheduled → sending) |
| Webhook | Dedupe by `event_id`; terminal statuses never overwritten |
| Retry | Only from `failed` status with explicit user action |

### Restart Safety

1. **RecoveryService** runs on startup
2. Reconciles `sending`/`unknown` via OpenWA status API
3. Requeues overdue `scheduled`/`queued` respecting working hours
4. Blocks jobs if OpenWA unhealthy
5. Emits recovery summary (requeued, reconciled, skipped, blocked)

---

## 7. Security & Privacy

- **No secrets in git** — `.env` gitignored, only `.env.example` committed
- **Token masking** — UI shows `***` for secrets, hints to edit `.env`
- **Webhook payload redaction** — Message content stripped before persistence
- **Phone masking** — Consider masking in dashboard logs (future)
- **Local-only** — Dashboard binds to localhost by default
- **Input validation** — File parsing guarded against malformed data

---

## 8. Observability

### Structured Logging

- JSON format with rotation (5MB × 5 files)
- Fields: `timestamp`, `level`, `logger`, `message`, `context`
- Log file: `logs/app.log`

### Health Indicators

| Component | Check |
|-----------|-------|
| Database | `init_db()` + connection test |
| Scheduler | `last_poll_at` timestamp |
| OpenWA | `health_check()` HTTP call |
| Webhook | Recent event receipt timestamp |

### Dashboard

- Auto-refresh (configurable, default 5s)
- Manual refresh button
- Last fetch timestamp displayed

---

## 9. Deployment Notes

### Development

```bash
# Terminal 1: Dashboard
streamlit run app.py

# Terminal 2: Worker
python -m src.scheduler.run_worker

# Terminal 3: Webhook (optional)
python -m src.webhook.server
```

### Production Considerations

- Use PostgreSQL instead of SQLite (change `DATABASE_URL`)
- Run worker as systemd service / Docker container
- Reverse proxy for Streamlit (nginx + SSL)
- Webhook public URL must be accessible from OpenWA container
- Consider Alembic for schema migrations
- Set `LOG_LEVEL=WARNING` in production

---

## 10. Future Extensibility

| Area | Current | Future |
|------|---------|--------|
| Database | SQLite | PostgreSQL (ready) |
| Worker | Single process | Distributed (Redis lock + shared rate limiter) |
| Webhook | FastAPI standalone | Integrated or separate service |
| Auth | None | Optional basic auth for dashboard |
| Templates | None | Message templates with variables |
| Analytics | Basic counters | Dashboard charts, export |

---

*End of Architecture Document*