"""Access token and audit log for the network doors (HTTP MCP server and proxy).

PMG_TOKEN   if set, every request must carry it as `X-PMG-Token: <token>` (the MCP server also accepts
            `Authorization: Bearer <token>`). The proxy needs its own header because `Authorization`
            belongs to the upstream API key.
Without a token the servers only start on a local address; to listen on any other address a token is required.
The audit log (`<PMG_DATA>/audit.log`, one JSON object per line) records what was done and when, never the text of memories.
"""
from __future__ import annotations

import hmac
import json
import os
import threading
import time
from typing import Mapping, Optional

from . import config

LOOPBACK = {"127.0.0.1", "localhost", "::1"}
MAX_AUDIT_BYTES = 5 * 1024 * 1024
_lock = threading.Lock()


def token() -> str:
    return os.environ.get("PMG_TOKEN", "").strip()


def is_local(host: str) -> bool:
    return host in LOOPBACK


def require_token_for(host: str) -> Optional[str]:
    """An error message if `host` is not local and no token is set, else None."""
    if not is_local(host) and not token():
        return ("Refusing to listen on a non-local address without a token. "
                "Set PMG_TOKEN to a long random value first (for example: python3 -c \"import secrets; print(secrets.token_urlsafe(32))\").")
    return None


def provided(headers: Mapping[str, str]) -> str:
    """The token a request carries, from X-PMG-Token or an `Authorization: Bearer` header."""
    lower = {k.lower(): v for k, v in headers.items()}
    if lower.get("x-pmg-token"):
        return lower["x-pmg-token"].strip()
    auth = lower.get("authorization", "")
    return auth[7:].strip() if auth.lower().startswith("bearer ") else ""


def allowed(headers: Mapping[str, str], expected: Optional[str] = None) -> bool:
    expected = token() if expected is None else expected
    if not expected:
        return True
    return hmac.compare_digest(provided(headers).encode(), expected.encode())


def asgi_guard(app, expected: Optional[str] = None):
    """Wrap an ASGI app so requests without the token get 401 (health checks excepted: none)."""
    expected = token() if expected is None else expected

    async def guarded(scope, receive, send):
        if scope["type"] == "http" and expected:
            headers = {k.decode("latin-1"): v.decode("latin-1") for k, v in scope.get("headers", [])}
            if not allowed(headers, expected):
                audit("auth_denied", door="mcp-http", path=scope.get("path", ""))
                body = b'{"error":"missing or wrong token"}'
                await send({"type": "http.response.start", "status": 401, "headers": [
                    (b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()),
                    (b"www-authenticate", b"Bearer")]})
                await send({"type": "http.response.body", "body": body})
                return
        elif scope["type"] == "websocket" and expected:
            await send({"type": "websocket.close", "code": 1008})
            return
        await app(scope, receive, send)

    return guarded


def audit(event: str, **fields) -> None:
    """Append one line to the audit log. Never raises, never takes memory text."""
    try:
        path = config.data_dir() / "audit.log"
        line = json.dumps({"t": round(time.time(), 3), "event": event, **fields}, separators=(",", ":"))
        with _lock:
            if path.exists() and path.stat().st_size > MAX_AUDIT_BYTES:
                os.replace(path, path.with_name("audit.log.1"))
            with open(path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
    except OSError:
        pass
