# OpenWA Integration Mapping (OKF-CONFIRMED)

**Status:** OKF-CONFIRMED — verified against real OpenWA container 2026-08-30
**Last Updated:** 2026-08-30 01:50 WIB
**Source:** Real `rmyndharis/OpenWA` v0.23.3 running at `http://localhost:2785` (session `wa-blast-test` `***REDACTED...`)
**Verified By:** `curl /api/health`, `curl /api/sessions/{id}`, `curl /api/sessions/{id}/messages/send-text`, `curl /api/sessions/{id}/webhooks`, `OpenWAClient` direct test, `WA-Bulk job 26116e19` real E2E

---

## Overview

Real OpenWA API uses session-scoped routes `POST /api/sessions/{sessionId}/...` with Bearer token `owa_k1_...`. Previous draft assumed `/api/send-text` flat — **real is session-scoped**.

---

## Real Endpoints (verified 2785)

| Operation | Method | Path | Description |
|-----------|--------|------|-------------|
| Health | GET | `/api/health` | Returns `{"status":"ok","version":"0.23.3"}` — no auth? With auth also ok |
| Session Status | GET | `/api/sessions/{sessionId}` | `{id,name,status:ready/phone/pushName}` — need Bearer |
| Send Text | POST | `/api/sessions/{sessionId}/messages/send-text` | Send text, body `{"chatId":"62...@c.us" or "lid","text":"..."}` |
| Check Contact | GET | `/api/sessions/{sessionId}/contacts/check/{number}` | `{exists, whatsappId}` — use for LID resolution |
| Webhooks List | GET | `/api/sessions/{sessionId}/webhooks` | List registered webhooks |
| Create Webhook | POST | `/api/sessions/{sessionId}/webhooks` | Body `{"url":"http://host.docker.internal:8502/webhook/openwa","events":["*"]}` |
| Swagger Docs | GET | `/api/docs` | UI, JSON at `/api/docs-json` (needs Bearer) |

**Auth:** `Authorization: Bearer <OPENWA_API_TOKEN>` — token in `WA-Bulk/OpenWA/data/.api-key` (`***REDACTED...`), also shown in dashboard `http://localhost:2785`.

---

## 1. Health Check

### Request
```http
GET /api/health
Authorization: Bearer owa_k1_...
```

### Real Response (200)
```json
{"status":"ok","timestamp":"2026-08-29T18:25:10.405Z","version":"0.23.3"}
```

### Session Health
```http
GET /api/sessions/***REDACTED
Authorization: Bearer owa_k1_...
```
→ `{"id":"8c...","status":"ready","phone":"6289527502815","pushName":"alif ..."}`
Client checks both: `/api/health` 200 + session `status=="ready"`.

### Client Mapping
- `OpenWAClient.health_check()` → `GET /api/health` + `GET /api/sessions/{id}` ready

---

## 2. Send Text Message (REAL)

### Request
```http
POST /api/sessions/***REDACTED/messages/send-text
Authorization: Bearer owa_k1_...
Content-Type: application/json

{"chatId":"6289527502815@c.us","text":"Halo Alif"}
```
`chatId` is `62...@c.us` or LID `159356876263600@lid` (from `contacts/check`). Client resolves via `_resolve_chat_id()` — tries `contacts/check`, fallback to `phone@c.us`.

### Real Response (200)
```json
{"messageId":"true_159356876263600@lid_3EB0FB38EAE21651DD157D_out","timestamp":1788027420}
```
`messageId` is provider_message_id stored in `SendAttempt.provider_message_id`.

### Error Examples
- `401 {"message":"Unauthorized","error":"Unauthorized","statusCode":401}` → category `auth`
- `404 {"message":"Session not found"}` → `unknown` (retry false)
- `500 {"type":"InternalServerError","error":"Cannot read properties of undefined"}` → fixed by v0.23.3 update (was bug in 0.8.16)

### Client Mapping
- `OpenWAClient.send_text(phone, message, idempotency_key)` → resolves chatId, POST, extracts `messageId`/`message_id`/`id`
- Fallback: if `POST /api/sessions/{id}/messages/send-text` 404 → try legacy `POST /api/send-text` body `{"phone_number","message","idempotency_key"}` for mock `127.0.0.1:8001/8002`

---

## 3. Get Message Status (not used in real — webhooks)

Real OpenWA v0.23 does **not** expose `GET /api/message/{id}` for status polling — status comes via webhooks `message.ack`. `OpenWAClient.get_message_status()` therefore tries legacy `GET /api/message/{id}` for mock compatibility and returns `None` for real (reconciliation via webhooks).

---

## 4. Webhook Events (REAL, verified)

### Registration
```http
POST /api/sessions/***REDACTED.../webhooks
Authorization: Bearer owa_k1_...
{
  "url":"http://host.docker.internal:8502/webhook/openwa",
  "events":["*"]
}
```
→ `{"id":"b2c27bc5-...","url":"http://host.docker.internal:8502/webhook/openwa","events":["*"],"active":true}`

**SSRF guard:** OpenWA blocks private IPs (192.168.x.x). Host's webhook `host.docker.internal:8502` → `192.168.65.254` is blocked unless `SSRF_ALLOWED_HOSTS=host.docker.internal` in `WA-Bulk/OpenWA/.env` + `docker compose up -d --force-recreate` → verified `SSRF_ALLOWED_HOSTS=host.docker.internal`.

### Real Event Delivery (observed)
- `POST /webhook/openwa` with JSON: `{"event":"message.sent","data":{"id":"true_..._out","from":"6289527502815@c.us","to":"...@c.us"}}` + later `{"event":"message.ack","data":{"id":"true_...","ack":1/2/3}}`
- `ack` levels: `0=sent? 1=sent 2=delivered 3=read` — mapping in `src/webhook/receiver.py`: `ack==3 → read`, `ack==2 → delivered`, else `sent`
- Legacy `message.delivered`/`message.read` still mapped for mock compatibility
- Signature: `X-OpenWA-Signature` HMAC-SHA256 via `WEBHOOK_SECRET` (skip if `change_me`)

### Verified Delivery
- After `send_text`, host webhook log: `POST /webhook/openwa 200 OK` ×2 per message (sent + ack)
- DB `RecipientMessage` `status` moved `sent → delivered` via `_is_webhook_transition_allowed()` (forward allowed)
- Job `26116e19` → `delivered` confirms webhook processed

---

## 5. Configuration Reference (REAL)

| Env Var | Value (real) | Description |
|---------|--------------|-------------|
| `OPENWA_BASE_URL` | `http://localhost:2785` | Base URL (host) — container listens 2785, not 8000 |
| `OPENWA_API_TOKEN` | `***REDACTEDaeb...` | From `WA-Bulk/OpenWA/data/.api-key` |
| `OPENWA_SESSION_ID` | `***REDACTED` | Name `wa-blast-test` |
| `OPENWA_TIMEOUT_SECONDS` | `30` | HTTP timeout |
| `WEBHOOK_SECRET` | `change_me` | HMAC secret (skip validation if change_me) |
| `WEBHOOK_PUBLIC_URL` | `http://host.docker.internal:8502/webhook/openwa` | For OpenWA container to call host's FastAPI 8502 |
| `SSRF_ALLOWED_HOSTS` | `host.docker.internal` | In `WA-Bulk/OpenWA/.env` — must be set, else webhook blocked |

---

## 6. Error Categories

| HTTP | Category | Retryable |
|------|----------|-----------|
| 401,403 | `auth` | No |
| 429 | `rate_limit` | Yes |
| 400,422 | `validation` | No |
| 500,502,503,504 | `server_error` | Yes |
| Timeout/Connect | `network` | Yes |
| Other 4xx | `unknown` | No |

---

## 7. Verification Checklist (DONE 2026-08-30 01:50)

- [x] Confirm health endpoint → `GET /api/health` + `GET /api/sessions/{id}` ready
- [x] Confirm send-text → `POST /api/sessions/{id}/messages/send-text` `{"chatId","text"}` → `{"messageId"}`
- [x] Confirm webhook → `POST /api/sessions/{id}/webhooks` `{"url":"host.docker.internal:8502","events":["*"]}` → active, need `SSRF_ALLOWED_HOSTS`
- [x] Confirm events → `message.sent` + `message.ack` with `ack` level → mapped to `delivered`/`read`
- [x] Update `src/integrations/openwa_client.py` → `_HEALTH_PATH`, `_SEND_TEXT_TEMPLATE`, `_CHECK_CONTACT_TEMPLATE`, `_is_webhook_transition_allowed`
- [x] Update `src/webhook/receiver.py` → ack level handling + legacy
- [x] Update `docs/openwa_integration.md` → this file
- [x] Run `pytest` → 42 passed, `ruff` → All checks passed, `test_real_job2.py` → delivered
- [x] Real E2E `curl` + `OpenWAClient` + `WA-Bulk job` → `true_...@lid_..._out`

---

## 8. Notes

1. **Session scoping is mandatory** — flat `/api/send-text` is legacy/mock only, fallback kept for tests.
2. **LID vs c.us**: Real WhatsApp uses LID `159...@lid` for self; `contacts/check` returns `whatsappId` — client uses it if exists.
3. **Data persistence**: After `git pull` + `docker compose build`, volume is `openwa_openwa-data` (not bind). Need `docker cp WA-Bulk/OpenWA/data/. <container>:/app/data/` + `chown openwa:openwa` + `POST /sessions/{id}/stop`+`start` to reclaim ownership.
4. **Container name** after rebuild is hash `fcea35120938_openwa-api` — use `docker ps --format "{{.Names}}"` not `openwa-api`.
5. Status updated 2026-08-30 01:50 → **OKF-CONFIRMED**.

*End of OKF-CONFIRMED document.*
