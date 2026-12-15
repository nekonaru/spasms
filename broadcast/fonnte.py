"""Minimal client for the Fonnte WhatsApp API.

The transport is injectable so tests never touch the network. The token is
only ever sent in the Authorization header and is never included in results,
detail strings, or log output.
"""

from dataclasses import dataclass
from typing import Callable

import requests

API_URL = "https://api.fonnte.com/send"
_MAX_DETAIL = 200


@dataclass(frozen=True)
class SendOutcome:
    """Result of a single send attempt."""

    ok: bool
    detail: str
    retryable: bool = False


def _short(text: object) -> str:
    flat = " ".join(str(text).split())
    if len(flat) > _MAX_DETAIL:
        return flat[: _MAX_DETAIL - 3] + "..."
    return flat


Transport = Callable[..., object]


def _default_transport(url, headers, data, timeout):
    return requests.post(url, headers=headers, data=data, timeout=timeout)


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
            return SendOutcome(False, _short(f"{type(exc).__name__}: {exc}"), retryable=True)

        status_code = getattr(response, "status_code", 0)
        try:
            payload = response.json()
        except Exception:
            retryable = status_code == 429 or status_code >= 500
            return SendOutcome(
                False,
                _short(f"HTTP {status_code}, non-JSON response: {response.text}"),
                retryable=retryable,
            )

        if status_code == 200 and isinstance(payload, dict) and payload.get("status") is True:
            reason = payload.get("message") or payload.get("reason") or "accepted by Fonnte"
            return SendOutcome(True, _short(reason))

        detail = ""
        if isinstance(payload, dict):
            detail = str(payload.get("message") or payload.get("reason") or payload.get("detail") or "")
        if not detail:
            detail = _short(getattr(response, "text", ""))
        retryable = status_code == 429 or status_code >= 500
        return SendOutcome(False, _short(f"HTTP {status_code}: {detail}"), retryable=retryable)
