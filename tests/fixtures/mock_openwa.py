"""Mock OpenWA server for integration testing.

Simulates the OpenWA container API based on OKF-DRAFT spec.
Run: python -m tests.fixtures.mock_openwa

Endpoints:
- GET /health
- POST /api/send-text
- GET /api/message/{provider_message_id}

This is a test double — replace with real OpenWA spec when available (Q1, Q2).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

import uvicorn
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Mock OpenWA Server")

# In-memory storage for mock state
_messages: dict[str, dict[str, Any]] = {}


class SendTextRequest(BaseModel):
    phone_number: str
    message: str
    idempotency_key: str | None = None


class SendTextResponse(BaseModel):
    success: bool
    message_id: str | None = None
    data: dict | None = None
    error: str | None = None


@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0-mock", "phone": "628123456789", "connected": True}


@app.post("/api/send-text")
async def send_text(
    request: SendTextRequest,
    authorization: str | None = Header(None),
    x_openwa_token: str | None = Header(None, alias="X-OpenWA-Token"),
):
    """Mock send text endpoint."""
    # Validate auth (Bearer token or header)
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    elif x_openwa_token:
        token = x_openwa_token

    if not token or token == "change_me":
        raise HTTPException(status_code=401, detail="Invalid or missing token")

    # Validate phone format
    if not request.phone_number.isdigit() or not request.phone_number.startswith("62"):
        raise HTTPException(status_code=400, detail="Invalid phone number format (must be E.164 62...)")

    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    # Success - generate message ID (no random failures for deterministic tests)
    message_id = f"msg_{uuid.uuid4().hex[:12]}"

    # Store for status lookup
    _messages[message_id] = {
        "message_id": message_id,
        "phone_number": request.phone_number,
        "message": request.message,
        "idempotency_key": request.idempotency_key,
        "status": "sent",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    return SendTextResponse(
        success=True,
        message_id=message_id,
        data={"message_id": message_id, "status": "sent"},
    )


@app.get("/api/message/{provider_message_id}")
async def get_message_status(
    provider_message_id: str,
    authorization: str | None = Header(None),
    x_openwa_token: str | None = Header(None, alias="X-OpenWA-Token"),
):
    """Mock message status endpoint."""
    # Validate auth
    token = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization[7:]
    elif x_openwa_token:
        token = x_openwa_token

    if not token or token == "change_me":
        raise HTTPException(status_code=401, detail="Invalid or missing token")

    if provider_message_id not in _messages:
        raise HTTPException(status_code=404, detail="Message not found")

    msg = _messages[provider_message_id]

    return {
        "message_id": provider_message_id,
        "status": msg["status"],
        "timestamp": msg["timestamp"],
        "phone_number": msg["phone_number"],
    }


@app.post("/__mock/set-status")
async def mock_set_status(provider_message_id: str, status: str):
    """Test helper: manually set message status."""
    if provider_message_id not in _messages:
        raise HTTPException(status_code=404, detail="Message not found")
    valid_statuses = ["sent", "delivered", "read", "failed", "pending"]
    if status not in valid_statuses:
        raise HTTPException(status_code=400, detail=f"Invalid status. Valid: {valid_statuses}")
    _messages[provider_message_id]["status"] = status
    return {"ok": True, "message_id": provider_message_id, "status": status}


@app.post("/__mock/reset")
async def mock_reset():
    """Test helper: reset all mock state."""
    global _messages
    _messages = {}
    return {"ok": True, "cleared": True}


@app.get("/__mock/messages")
async def mock_list_messages():
    """Test helper: list all stored messages."""
    return {"messages": list(_messages.values())}


def main():
    print("Starting Mock OpenWA Server on http://localhost:8001")
    print("Test endpoints:")
    print("  GET  /health")
    print("  POST /api/send-text")
    print("  GET  /api/message/{id}")
    print("Test helpers:")
    print("  POST /__mock/set-status")
    print("  POST /__mock/reset")
    print("  GET  /__mock/messages")
    uvicorn.run(app, host="0.0.0.0", port=8001, log_level="info")


if __name__ == "__main__":
    main()
