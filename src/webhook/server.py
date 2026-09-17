"""Webhook server for OpenWA callbacks.

Runs as a standalone FastAPI server on a separate port (default 8502).
Receives webhook events from OpenWA and processes them via WebhookService.

Usage:
    python -m src.webhook.server

Environment:
    WEBHOOK_PORT (default: 8502)
    All other settings from .env via Settings (DB overrides for webhook_secret).
"""
from __future__ import annotations

import logging

import uvicorn
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from src.config.db_settings import load_effective_settings
from src.config.settings import load_settings
from src.repositories.database import get_session_factory, init_db
from src.webhook.receiver import WebhookService, validate_signature

logger = logging.getLogger(__name__)

app = FastAPI(title="WA-Bulk Webhook Receiver")

_settings = load_settings()
_session_factory = get_session_factory(_settings)
init_db(_settings)


def _eff_settings():
    try:
        s = _session_factory()
        try:
            return load_effective_settings(s)
        finally:
            s.close()
    except Exception:
        return _settings


@app.post("/webhook/openwa")
async def receive_webhook(
    request: Request,
    x_openwa_signature: str | None = Header(None, alias="X-OpenWA-Signature"),
    x_signature: str | None = Header(None, alias="X-Signature"),
):
    """Receive webhook event from OpenWA container."""
    eff = _eff_settings()
    body = await request.body()
    signature = x_openwa_signature or x_signature

    # Validate signature if secret configured (use DB override)
    if not validate_signature(body, signature or "", eff.webhook_secret):
        raise HTTPException(status_code=401, detail="Invalid signature")

    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON") from None

    session = _session_factory()
    try:
        service = WebhookService(session, eff)
        is_duplicate = service.receive(payload, dict(request.headers))
        return JSONResponse(
            {"status": "ok", "duplicate": is_duplicate},
            status_code=200,
        )
    finally:
        session.close()


@app.get("/health")
async def health():
    return {"status": "ok", "service": "wa-bulk-webhook"}


def main():
    port = _settings.webhook_port
    logger.info("Starting WA-Bulk webhook server on port %s...", port)
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")


if __name__ == "__main__":
    main()
