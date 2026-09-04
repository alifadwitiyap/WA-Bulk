# WA-Bulk Runbook

**Status:** Draft
**Last Updated:** 2026-08-29
**Version:** 0.1.0

---

## 1. Quick Start

### Prerequisites

- Python 3.10+
- `rmyndharis/OpenWA` container running on `http://localhost:8000`
- Windows/Linux/macOS

### Installation

```bash
# 1. Clone / navigate to project
cd D:\project\WA-Bulk

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/macOS

# 3. Install dependencies
pip install -e ".[dev]"

# 4. Configure environment
cp .env.example .env
# Edit .env with your OpenWA token, webhook secret, etc.

# 5. Initialize database (auto-creates on first run)
# Tables created automatically via SQLAlchemy create_all()
```

---

## 2. Configuration

### Required Settings (`.env`)

| Variable | Description | Example |
|----------|-------------|---------|
| `OPENWA_BASE_URL` | OpenWA container URL | `http://localhost:8000` |
| `OPENWA_API_TOKEN` | Bearer token for OpenWA | `owa_k1_xxx` |
| `WEBHOOK_SECRET` | HMAC secret for webhook validation | `your-secret` |
| `WEBHOOK_PUBLIC_URL` | Public URL OpenWA calls back | `https://your-domain/webhook/openwa` |

### Optional Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `APP_TIMEZONE` | `Asia/Jakarta` | Timezone for scheduling |
| `DATABASE_URL` | `sqlite:///data/wa_bulk.db` | SQLite (dev) or PostgreSQL (prod) |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `SCHEDULER_POLL_SECONDS` | `15` | Worker poll interval |
| `MAX_MESSAGES_PER_MINUTE` | `10` | Rate limit |
| `MAX_MESSAGES_PER_HOUR` | `100` | Rate limit |
| `MAX_MESSAGES_PER_DAY` | `500` | Rate limit |
| `MIN_DELAY_SECONDS` | `5` | Min delay between sends |
| `MAX_DELAY_SECONDS` | `15` | Max delay between sends |
| `BATCH_SIZE` | `10` | Max sends per poll cycle |
| `COOLDOWN_AFTER_CONSECUTIVE_FAILURES` | `5` | Failures before cooldown |
| `COOLDOWN_SECONDS` | `900` | Cooldown duration (15 min) |
| `MAX_RETRIES` | `3` | Max retry attempts |
| `RETRY_BACKOFF_SECONDS` | `60` | Base backoff (exponential) |
| `WORKING_HOURS_ENABLED` | `false` | Enable time window |
| `WORKING_HOURS_START` | `00:00` | Window start |
| `WORKING_HOURS_END` | `23:59` | Window end |
| `WORKING_DAYS` | `mon,tue,wed,thu,fri,sat,sun` | Active days |

---

## 3. Running the Application

### Development Mode (3 Terminals)

```bash
# Terminal 1: Streamlit Dashboard (port 8501)
streamlit run app.py

# Terminal 2: Worker/Scheduler
python -m src.scheduler.run_worker

# Terminal 3: Webhook Server (port 8502) - optional
python -m src.webhook.server
```

### Production Mode (systemd example)

```ini
# /etc/systemd/system/wa-bulk-dashboard.service
[Unit]
Description=WA-Bulk Streamlit Dashboard
After=network.target

[Service]
Type=simple
User=wa-bulk
WorkingDirectory=/opt/wa-bulk
Environment=PATH=/opt/wa-bulk/venv/bin
ExecStart=/opt/wa-bulk/venv/bin/streamlit run app.py --server.port=8501 --server.address=0.0.0.0
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```ini
# /etc/systemd/system/wa-bulk-worker.service
[Unit]
Description=WA-Bulk Worker/Scheduler
After=network.target wa-bulk-dashboard.service

[Service]
Type=simple
User=wa-bulk
WorkingDirectory=/opt/wa-bulk
Environment=PATH=/opt/wa-bulk/venv/bin
ExecStart=/opt/wa-bulk/venv/bin/python -m src.scheduler.run_worker
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

```ini
# /etc/systemd/system/wa-bulk-webhook.service
[Unit]
Description=WA-Bulk Webhook Receiver
After=network.target

[Service]
Type=simple
User=wa-bulk
WorkingDirectory=/opt/wa-bulk
Environment=PATH=/opt/wa-bulk/venv/bin
ExecStart=/opt/wa-bulk/venv/bin/python -m src.webhook.server
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now wa-bulk-dashboard wa-bulk-worker wa-bulk-webhook
```

---

## 4. OpenWA Container Setup

```bash
# Pull and run OpenWA (adjust as needed)
docker run -d \
  --name openwa \
  -p 8000:8000 \
  -e SESSION_NAME=wa-bulk \
  -e WEBHOOK_URL=http://host.docker.internal:8502/webhook/openwa \
  rmyndharis/openwa:latest

# Verify health
curl http://localhost:8000/health
```

**Note:** On Windows, use `host.docker.internal` for host access. On Linux, use host IP or `network_mode=host`.

---

## 5. Common Operations

### Create a New Job

1. Open dashboard: `http://localhost:8501`
2. Go to **Upload & Create Job**
3. Upload `.xlsx` or `.csv` with columns:
   - `phone_number` (required)
   - `message` (required)
   - `send_at` (optional, ISO format or `YYYY-MM-DD HH:MM`)
4. Review validation summary
5. Click **✔ Konfirmasi — Create Job / Start Sending**

### Pause / Resume / Cancel Job

1. Go to **Jobs** page
2. Select job from dropdown
3. Click **⏸ Pause**, **▶ Resume**, or **✖ Cancel**

### Retry Failed Recipient

1. Go to **Job Detail**
2. Select job
3. Filter status = `failed`
4. Select recipient → **↻ Retry selected**

### Update Settings

1. Go to **Settings** page
2. Modify guard config, working hours, etc.
3. Click **Save** / **Save working hours**
4. Changes take effect immediately (hot-reload from DB)

### Check OpenWA Health

1. Go to **Settings** → **OpenWA Connection**
2. Click **Test OpenWA Health**
3. ✅ Green = healthy, ❌ Red = check container

---

## 6. Troubleshooting

### Dashboard won't start

```bash
# Check port conflict
netstat -ano | findstr :8501

# Check Python env
venv\Scripts\python -c "import streamlit; print(streamlit.__version__)"
```

### Worker not sending messages

1. Check OpenWA health: `curl http://localhost:8000/health`
2. Check worker logs: `logs/app.log`
3. Verify token in `.env` matches OpenWA
4. Check kill switch: Settings → Guard → `kill_switch_enabled` = false
5. Check rate limits: may be at daily cap

### Messages stuck in "sending"

- Worker crashed mid-send → RecoveryService runs on restart
- OpenWA timeout → Check `send_attempts` table for `timeout` status
- Webhook not received → Check webhook server running, OpenWA config

### Scheduled messages not sending

1. Verify `send_at` parsed correctly (check `recipient_messages.send_at`)
2. Check working hours: Settings → Working Hours
3. Check timezone: `APP_TIMEZONE` in `.env`
4. Job status must be `queued` or `running` (not `draft`)

### Database locked / WAL issues

```bash
# Check for stale -wal/-shm files
ls -la data/

# If stuck, stop all processes and remove:
del data\wa_bulk.db-wal
del data\wa_bulk.db-shm
```

### Webhook not receiving events

1. Verify `WEBHOOK_PUBLIC_URL` accessible from OpenWA container
2. Check `WEBHOOK_SECRET` matches OpenWA config
3. Check webhook server logs
4. Test manually:
   ```bash
   curl -X POST http://localhost:8502/webhook/openwa \
     -H "Content-Type: application/json" \
     -d '{"event_id":"test1","event_type":"message.sent","provider_message_id":"msg123"}'
   ```

---

## 7. Recovery Procedures

### After App/Server Restart

1. Start dashboard + worker
2. RecoveryService runs automatically on worker startup
3. Check recovery summary in logs:
   - `requeued`: Overdue messages requeued
   - `reconciled`: Stuck `sending` messages resolved via OpenWA
   - `skipped`: Scheduled messages deferred to next working hours
   - `blocked`: Jobs paused due to OpenWA unhealthy

### After OpenWA Container Restart

1. Wait for OpenWA `health_check` to pass
2. Worker will auto-recover (RecoveryService runs periodically)
3. Jobs in `blocked` → `queued` automatically
4. Stuck `sending` → reconciled via status API

### Manual Recovery

```bash
# Check stuck recipients
sqlite3 data/wa_bulk.db "SELECT * FROM recipient_messages WHERE status IN ('sending','unknown');"

# Force requeue (careful!)
sqlite3 data/wa_bulk.db "UPDATE recipient_messages SET status='queued' WHERE status='sending';"
```

---

## 8. Database Maintenance

### Backup

```bash
# SQLite backup (online, consistent)
sqlite3 data/wa_bulk.db ".backup backup_$(date +%F).db"
```

### Migration to PostgreSQL

1. Update `DATABASE_URL=postgresql://user:pass@host/db`
2. Install `psycopg2-binary`: `pip install psycopg2-binary`
3. Run Alembic migrations (when available) or `init_db()` will create tables
4. Data migration: use `pgloader` or custom script

### Cleanup Old Data

```sql
-- Archive completed jobs older than 90 days
-- (Implement as scheduled task when needed)
```

---

## 9. Monitoring & Alerts

### Key Metrics to Watch

| Metric | Healthy | Warning | Critical |
|--------|---------|---------|----------|
| Worker last poll | < 30s ago | > 60s | > 5min |
| OpenWA health | OK | Slow | Failed |
| Daily sends | < 80% limit | > 80% | At limit |
| Failed rate | < 5% | 5-20% | > 20% |
| Queue depth | < 100 | 100-1000 | > 1000 |

### Log Analysis

```bash
# Error summary
grep '"level": "ERROR"' logs/app.log | jq .

# Send attempts today
grep '"message": "send_text"' logs/app.log | wc -l
```

---

## 10. Security Checklist

- [ ] `.env` not committed to git
- [ ] `OPENWA_API_TOKEN` rotated periodically
- [ ] `WEBHOOK_SECRET` is strong random string
- [ ] Dashboard not exposed to public internet without auth
- [ ] Database file permissions restricted
- [ ] Log files don't contain full phone numbers (future: masking)
- [ ] HTTPS for webhook public URL in production

---

## 11. Useful Commands Reference

```bash
# Run tests
python -m pytest tests/ -v

# Lint
ruff check .

# Format
ruff format .

# Check DB tables
sqlite3 data/wa_bulk.db ".tables"

# View job summary
sqlite3 data/wa_bulk.db "SELECT id, name, status, total_recipients, sent_count, failed_count FROM jobs;"

# View recipient statuses
sqlite3 data/wa_bulk.db "SELECT status, COUNT(*) FROM recipient_messages GROUP BY status;"

# View recent attempts
sqlite3 data/wa_bulk.db "SELECT * FROM send_attempts ORDER BY created_at DESC LIMIT 20;"

# View webhook events
sqlite3 data/wa_bulk.db "SELECT * FROM webhook_events ORDER BY received_at DESC LIMIT 20;"
```

---

## 12. Support & Escalation

### When to Escalate

- OpenWA container repeatedly unhealthy
- Messages not delivering despite healthy OpenWA
- Database corruption / locked
- Security incident (token leak, unauthorized access)

### Information to Collect

1. `logs/app.log` (last 1000 lines)
2. `sqlite3 data/wa_bulk.db ".dump"` (schema + data)
3. OpenWA container logs: `docker logs openwa`
4. Steps to reproduce

---

*End of Runbook. Update with operational learnings.*