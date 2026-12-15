"""Minimal client for the Fonnte WhatsApp API.

The transport is injectable so tests never touch the network. The token is
only ever sent in the Authorization header and is never included in results,
detail strings, or log output.
"""

import re
from dataclasses import dataclass
from typing import Callable

import requests

API_URL = "https://api.fonnte.com/send"
_MAX_DETAIL = 200
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


@dataclass(frozen=True)
class SendOutcome:
    """Result of a single send attempt."""

    ok: bool
    detail: str
    retryable: bool = False
    retry_after: float | None = None


def _retry_after(response: object) -> float | None:
    """Read a sane Retry-After header (seconds), if the server sent one."""
    headers = getattr(response, "headers", None)
    value = headers.get("Retry-After") if hasattr(headers, "get") else None
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return None
    return seconds if 0 < seconds <= 3600 else None


def _short(text: object, secret: str = "") -> str:
    """Flatten, scrub the token, strip terminal control characters, truncate."""
    flat = " ".join(str(text).split())
    if secret:
        flat = flat.replace(secret, "[redacted]")
    flat = _CONTROL_RE.sub("", flat)
    if len(flat) > _MAX_DETAIL:
        return flat[: _MAX_DETAIL - 3] + "..."
    return flat


Transport = Callable[..., object]


def _default_transport(url, headers, data, timeout):
    return requests.post(url, headers=headers, data=data, timeout=timeout)


def _is_retryable_status(status_code: int) -> bool:
    """Transient HTTP failures: timeouts, rate limits, and server errors."""
    return status_code in (408, 425, 429) or status_code >= 500


def _response_text(response: object) -> str:
    try:
        return str(getattr(response, "text", "") or "")
    except Exception:
        return ""


class FonnteClient:
    """Send one message to one number through Fonnte."""

    def __init__(self, token: str, timeout: float = 15.0, transport: Transport | None = None):
        if not token or not token.strip():
            raise ValueError("empty Fonnte token")
        self._token = token.strip()
        self.timeout = timeout
        self._transport = transport or _default_transport

    def send(self, target: str, message: str) -> SendOutcome:
        try:
            response = self._transport(
                API_URL,
                headers={"Authorization": self._token},
                data={"target": target, "message": message},
                timeout=self.timeout,
            )
        except Exception as exc:  # network errors are safe to retry
            return SendOutcome(
                False, _short(f"{type(exc).__name__}: {exc}", self._token), retryable=True
            )

        status_code = getattr(response, "status_code", 0)
        retryable = _is_retryable_status(status_code)
        try:
            payload = response.json()
        except Exception:
            return SendOutcome(
                False,
                _short(f"HTTP {status_code}, non-JSON response: {_response_text(response)}", self._token),
                retryable=retryable,
                retry_after=_retry_after(response),
            )

        if 200 <= status_code < 300 and isinstance(payload, dict) and payload.get("status") is True:
            reason = payload.get("message") or payload.get("reason") or "accepted by Fonnte"
            return SendOutcome(True, _short(reason, self._token))

        detail = ""
        if isinstance(payload, dict):
            detail = str(payload.get("message") or payload.get("reason") or payload.get("detail") or "")
        if not detail:
            detail = _short(_response_text(response), self._token)
        return SendOutcome(
            False,
            _short(f"HTTP {status_code}: {detail}", self._token),
            retryable=retryable,
            retry_after=_retry_after(response),
        )
