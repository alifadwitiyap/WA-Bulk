"""OpenWA client adapter — REAL SPEC (verified 2026-08-30 against OpenWA v0.23+).

Why: abstraction so OpenWA endpoint details don't leak into business logic.
Verified endpoints (from /api/docs-json):
  - Health: GET /api/health
  - Session: GET /api/sessions/{sessionId}  (status ready)
  - Check contact: GET /api/sessions/{sessionId}/contacts/check/{number}
  - Send text: POST /api/sessions/{sessionId}/messages/send-text  {chatId, text}
  - Webhooks: POST/GET /api/sessions/{sessionId}/webhooks  {url, events, secret}
Payload docs: SendTextMessageDto requires chatId (e.g. 62812...@c.us or ...@lid) + text.
Auth: Authorization: Bearer <OPENWA_API_TOKEN>
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

from src.config.settings import Settings

logger = logging.getLogger(__name__)

_HEALTH_PATH = "/api/health"
_SESSION_PATH_TEMPLATE = "/api/sessions/{sessionId}"
_START_SESSION_PATH_TEMPLATE = "/api/sessions/{sessionId}/start"
_CREATE_SESSION_PATH = "/api/sessions"
_CHECK_CONTACT_TEMPLATE = "/api/sessions/{sessionId}/contacts/check/{number}"
_SEND_TEXT_TEMPLATE = "/api/sessions/{sessionId}/messages/send-text"
_WEBHOOKS_TEMPLATE = "/api/sessions/{sessionId}/webhooks"
# Legacy mock paths
_LEGACY_HEALTH_PATH = "/health"
_LEGACY_SEND_TEXT_PATH = "/api/send-text"
_LEGACY_STATUS_TEMPLATE = "/api/message/{provider_id}"


class OpenWAError(Exception):
    """Base error for OpenWA client failures."""


class AuthError(OpenWAError):
    """Authentication / token rejected."""


class RateLimitError(OpenWAError):
    """Rate limited by provider."""


class NetworkError(OpenWAError):
    """Network-level failure (timeout, connection)."""


class ValidationError(OpenWAError):
    """Request rejected by provider (bad phone/payload)."""


class UnknownError(OpenWAError):
    """Unexpected / unmapped provider error."""


@dataclass
class SendResult:
    """Outcome of a send_text call."""

    success: bool
    provider_message_id: str | None = None
    error_category: str | None = None
    error_message: str | None = None
    raw_response: str | None = None


def _map_http_error(status: int, body: str) -> OpenWAError:
    if status in (401, 403):
        return AuthError(body)
    if status == 429:
        return RateLimitError(body)
    if status in (400, 422):
        return ValidationError(body)
    if status >= 500:
        return UnknownError(body)
    return UnknownError(f"HTTP {status}: {body}")


class OpenWAClient:
    """Config-driven HTTP client for the OpenWA container (real spec)."""

    def __init__(self, settings: Settings):
        self._base_url = settings.openwa_base_url.rstrip("/")
        self._token = settings.openwa_api_token
        self._session_id = (getattr(settings, "openwa_session_id", "") or "").strip()
        self._timeout = settings.openwa_timeout_seconds
        self._headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        url = f"{self._base_url}{path}"
        try:
            resp = httpx.request(
                method, url, headers=self._headers, timeout=self._timeout, **kwargs
            )
        except httpx.TimeoutException as exc:
            raise NetworkError(f"timeout after {self._timeout}s: {url}") from exc
        except httpx.ConnectError as exc:
            raise NetworkError(f"connection failed: {url}") from exc
        except httpx.RequestError as exc:
            raise NetworkError(f"request error: {exc}") from exc
        return resp

    # --- health -------------------------------------------------------------
    def health_check(self) -> bool:
        """Return True if OpenWA is reachable AND session is ready.

        Falls back to legacy /health for mock servers.
        """
        try:
            resp = self._request("GET", _HEALTH_PATH)
            if resp.status_code == 404:
                resp = self._request("GET", _LEGACY_HEALTH_PATH)
        except OpenWAError:
            return False
        if resp.status_code != 200:
            # try legacy too
            try:
                legacy = self._request("GET", _LEGACY_HEALTH_PATH)
                if legacy.status_code == 200:
                    return True
            except OpenWAError:
                pass
            return False
        # also check session ready if we have a session id AND server is not mock (mock has no session)
        if self._session_id and "127.0.0.1:8001" not in self._base_url and "127.0.0.1:8002" not in self._base_url:
            try:
                sresp = self._request(
                    "GET", _SESSION_PATH_TEMPLATE.format(sessionId=self._session_id)
                )
            except OpenWAError:
                return False
            if sresp.status_code != 200:
                return False
            try:
                data = sresp.json()
                return data.get("status") == "ready"
            except ValueError:
                return False
        return True

    def session_status(self) -> dict | None:
        """Return session dict or None."""
        if not self._session_id:
            return None
        try:
            resp = self._request("GET", _SESSION_PATH_TEMPLATE.format(sessionId=self._session_id))
        except OpenWAError:
            return None
        if resp.status_code != 200:
            return None
        return self._safe_json(resp)

    # --- auto-start / auto-retry / scan-QR notification ----------------------
    def session_needs_scan(self) -> bool:
        """True if the session is in a status that requires QR scan to resume.

        OpenWA statuses: 'created' | 'opening' | 'scanQR'|'qrScan'|'qr' | 'connected' | 'connected'/'ready' | ...
        """
        data = self.session_status()
        if not data:
            return False
        status = (data.get("status") or "").lower()
        return status in ("scanqr", "qrscan", "qr", "created", "opening")

    def ensure_session_started(
        self, max_retries: int = 3, sleep_seconds: float = 2.0
    ) -> tuple[bool, str]:
        """Auto-start the OpenWA session and auto-retry if it needs a scan.

        Why: OpenWA sessions can get stuck in 'created'/'opening'/'scanQR'
        status after a container restart or network blip. When health is down
        but the server is up, we POST /start to try to recover without user
        intervention. If the session requires a fresh QR scan, the caller
        should warn the user to scan again.

        Args:
            max_retries: how many times to retry POST /start.
            sleep_seconds: delay between retries.

        Returns:
            (ok, message) — ok=True means session is ready/connected.
        """
        if not self._session_id:
            return (False, "OPENWA_SESSION_ID not configured")

        # Already ready? nothing to do.
        data = self.session_status()
        if data and (data.get("status") or "").lower() in ("ready", "connected"):
            return (True, "session ready")

        # Check server reachability separately from session readiness so we
        # don't conflate "server down" with "session disconnected".
        try:
            resp = self._request("GET", _HEALTH_PATH)
            server_ok = resp.status_code in (200, 201, 202)
        except OpenWAError:
            server_ok = False

        if not server_ok:
            return (False, "OpenWA server not reachable")

        attempt = 0
        while attempt < max_retries:
            try:
                resp = self._request(
                    "POST", _START_SESSION_PATH_TEMPLATE.format(sessionId=self._session_id)
                )
                if resp.status_code in (200, 201, 202):
                    logger.info("OpenWA session auto-start attempt %d succeeded", attempt + 1)
                    # Give it a moment then re-check status.
                    time.sleep(sleep_seconds)
                    data = self.session_status()
                    if data:
                        status = (data.get("status") or "").lower()
                        if status in ("ready", "connected"):
                            return (True, "session started and ready")
                        if status in ("scanqr", "qrscan", "qr", "created", "opening"):
                            return (
                                False,
                                "session started but needs QR scan — please scan the QR code on the OpenWA page",
                            )
                    return (False, "session start accepted but status unclear")
            except OpenWAError as exc:
                logger.debug("session start attempt %d failed: %s", attempt + 1, exc)

            attempt += 1
            time.sleep(sleep_seconds)

        return (False, "failed to start session after retries")

    # --- contact / chatId resolution ---------------------------------------
    def _resolve_chat_id(self, phone_number: str) -> str:
        """Resolve phone_number (628...) to chatId for send.

        Uses /contacts/check/{number} — if whatsappId exists, use it (covers @lid),
        otherwise fall back to phone@c.us. Why: OpenWA now uses LID for many numbers.
        Mock servers are skipped.
        """
        if not self._session_id or "127.0.0.1:8001" in self._base_url or "127.0.0.1:8002" in self._base_url:
            return f"{phone_number}@c.us"
        try:
            resp = self._request(
                "GET",
                _CHECK_CONTACT_TEMPLATE.format(sessionId=self._session_id, number=phone_number),
            )
            if resp.status_code == 200:
                data = self._safe_json(resp)
                wid = data.get("whatsappId")
                if wid:
                    return str(wid)
        except OpenWAError as exc:
            logger.debug("contact check failed for %s: %s", phone_number, exc)
        return f"{phone_number}@c.us"

    # --- send ---------------------------------------------------------------
    def send_text(self, phone_number: str, message: str, idempotency_key: str) -> SendResult:
        """Send a text message to a single recipient.

        Args:
            phone_number: E.164 normalized number (62...).
            message: message body.
            idempotency_key: stable correlation key (kept for dedup/audit; not sent to OpenWA).

        Returns:
            SendResult with success flag, provider_message_id, and error info.
        """
        # Mock fallback: if no session or mock base_url, use legacy endpoint
        is_mock = "127.0.0.1:8001" in self._base_url or "127.0.0.1:8002" in self._base_url
        if is_mock:
            payload = {
                "phone_number": phone_number,
                "message": message,
                "idempotency_key": idempotency_key,
            }
            try:
                resp = self._request("POST", _LEGACY_SEND_TEXT_PATH, json=payload)
            except OpenWAError as exc:
                return SendResult(success=False, error_category="network", error_message=str(exc))
            raw = resp.text
            if resp.status_code in (200, 201, 202):
                data = self._safe_json(resp)
                provider_id = self._extract_provider_id(data)
                return SendResult(success=True, provider_message_id=provider_id, raw_response=raw)
            if resp.status_code == 429:
                return SendResult(success=False, error_category="rate_limit", error_message=raw, raw_response=raw)
            if resp.status_code in (401, 403):
                return SendResult(success=False, error_category="auth", error_message=raw, raw_response=raw)
            if resp.status_code in (400, 422):
                return SendResult(success=False, error_category="validation", error_message=raw, raw_response=raw)
            if resp.status_code >= 500:
                return SendResult(success=False, error_category="server_error", error_message=raw, raw_response=raw)
            return SendResult(success=False, error_category="unknown", error_message=raw, raw_response=raw)

        if not self._session_id:
            return SendResult(success=False, error_category="validation", error_message="OPENWA_SESSION_ID not configured")

        chat_id = self._resolve_chat_id(phone_number)
        payload = {"chatId": chat_id, "text": message}

        try:
            resp = self._request(
                "POST",
                _SEND_TEXT_TEMPLATE.format(sessionId=self._session_id),
                json=payload,
            )
            # Fallback to legacy if new endpoint 404 (mock-compat)
            if resp.status_code == 404:
                legacy_payload = {"phone_number": phone_number, "message": message, "idempotency_key": idempotency_key}
                resp = self._request("POST", _LEGACY_SEND_TEXT_PATH, json=legacy_payload)
        except OpenWAError as exc:
            return SendResult(success=False, error_category="network", error_message=str(exc))

        raw = resp.text
        if resp.status_code in (200, 201, 202):
            data = self._safe_json(resp)
            provider_id = self._extract_provider_id(data)
            return SendResult(success=True, provider_message_id=provider_id, raw_response=raw)
        if resp.status_code == 429:
            return SendResult(success=False, error_category="rate_limit", error_message=raw, raw_response=raw)
        if resp.status_code in (401, 403):
            return SendResult(success=False, error_category="auth", error_message=raw, raw_response=raw)
        if resp.status_code in (400, 422):
            return SendResult(success=False, error_category="validation", error_message=raw, raw_response=raw)
        if resp.status_code >= 500:
            return SendResult(success=False, error_category="server_error", error_message=raw, raw_response=raw)
        return SendResult(success=False, error_category="unknown", error_message=raw, raw_response=raw)

    def get_message_status(self, provider_message_id: str) -> dict | None:
        """Fetch latest status for a provider message; None if unknown.

        Real OpenWA v0.23 uses webhooks (message.ack) for delivery; mock uses GET /api/message/{id}.
        We try legacy endpoint for mock compat, then return None for real.
        """
        # Try legacy mock endpoint first (works for mock, harmless for real — will 404)
        try:
            resp = self._request("GET", _LEGACY_STATUS_TEMPLATE.format(provider_id=provider_message_id))
            if resp.status_code == 200:
                return self._safe_json(resp)
        except OpenWAError:
            pass
        return None

    # --- webhooks -----------------------------------------------------------
    def list_webhooks(self) -> list[dict]:
        if not self._session_id:
            return []
        try:
            resp = self._request("GET", _WEBHOOKS_TEMPLATE.format(sessionId=self._session_id))
        except OpenWAError:
            return []
        if resp.status_code != 200:
            return []
        data = self._safe_json(resp)
        if isinstance(data, list):
            return data
        return []

    def create_webhook(self, url: str, events: list[str] | None = None, secret: str | None = None) -> dict | None:
        if not self._session_id:
            return None
        body: dict[str, Any] = {"url": url}
        body["events"] = events or ["*"]
        if secret and secret != "change_me":
            body["secret"] = secret
        try:
            resp = self._request(
                "POST", _WEBHOOKS_TEMPLATE.format(sessionId=self._session_id), json=body
            )
        except OpenWAError as exc:
            logger.error("create_webhook failed: %s", exc)
            return None
        if resp.status_code not in (200, 201, 202):
            logger.error("create_webhook HTTP %s: %s", resp.status_code, resp.text[:500])
            return None
        return self._safe_json(resp)

    def delete_webhook(self, webhook_id: str) -> bool:
        if not self._session_id:
            return False
        try:
            resp = self._request(
                "DELETE", f"{_WEBHOOKS_TEMPLATE.format(sessionId=self._session_id)}/{webhook_id}"
            )
        except OpenWAError:
            return False
        return resp.status_code in (200, 202, 204)

    # -- helpers ---------------------------------------------------------------
    @staticmethod
    def _safe_json(resp: httpx.Response) -> dict:
        try:
            return resp.json()
        except ValueError:
            return {}

    @staticmethod
    def _extract_provider_id(data: dict) -> str | None:
        """Extract provider message id from real OpenWA response shape."""
        for key in ("messageId", "message_id", "id", "msg_id"):
            if key in data:
                return str(data[key])
        if isinstance(data.get("data"), dict):
            inner = data["data"]
            for key in ("messageId", "message_id", "id", "msg_id"):
                if key in inner:
                    return str(inner[key])
        # OpenWA MessageResponseDto is {messageId, timestamp}
        return data.get("messageId") or data.get("message_id")


class OpenWAClientFactory:
    """Creates OpenWAClient instances (allows injection of test doubles)."""

    def __init__(self, settings: Settings, client_class=OpenWAClient):
        self._settings = settings
        self._client_class = client_class

    def create(self, settings: Settings | None = None) -> OpenWAClient:
        return self._client_class(settings or self._settings)
