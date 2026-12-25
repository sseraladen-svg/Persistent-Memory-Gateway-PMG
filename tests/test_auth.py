import asyncio
import json
import os
import threading
import unittest
import urllib.error
import urllib.request

from pmg import auth, proxy
from pmg.store import Memory

from helpers import IsolatedTestCase
from test_proxy import FakeUpstream


def call_asgi(app, headers):
    sent = []

    async def inner(scope, receive, send):
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    async def send(msg):
        sent.append(msg)

    scope = {"type": "http", "path": "/mcp", "headers": [(k.encode(), v.encode()) for k, v in headers.items()]}
    asyncio.run(auth.asgi_guard(inner, "secret-token")(scope, None, send))
    return sent[0]["status"]


class AuthTests(IsolatedTestCase):
    def setUp(self):
        super().setUp()
        self._tok = os.environ.get("PMG_TOKEN")
        self.addCleanup(self._reset)

    def _reset(self):
        os.environ.pop("PMG_TOKEN", None) if self._tok is None else os.environ.__setitem__("PMG_TOKEN", self._tok)

    def test_non_local_host_needs_token(self):
        os.environ.pop("PMG_TOKEN", None)
        self.assertIsNotNone(auth.require_token_for("0.0.0.0"))
        self.assertIsNone(auth.require_token_for("127.0.0.1"))
        os.environ["PMG_TOKEN"] = "x" * 20
        self.assertIsNone(auth.require_token_for("0.0.0.0"))

    def test_asgi_guard(self):
        self.assertEqual(call_asgi(None or (lambda *a: None), {}), 401)
        self.assertEqual(call_asgi(None or (lambda *a: None), {"x-pmg-token": "wrong"}), 401)
        self.assertEqual(call_asgi(None, {"x-pmg-token": "secret-token"}), 200)
        self.assertEqual(call_asgi(None, {"authorization": "Bearer secret-token"}), 200)

    def test_proxy_requires_token_and_hides_it_from_upstream(self):
        os.environ["PMG_TOKEN"] = "secret-token"
        upstream = FakeUpstream()
        server = proxy.make_server(upstream.url, Memory(), None, "127.0.0.1", 0)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        self.addCleanup(upstream.stop)
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def get(headers):
            req = urllib.request.Request(base + "/v1/models", headers=headers)
            try:
                return urllib.request.urlopen(req, timeout=5).status
            except urllib.error.HTTPError as err:
                return err.code

        self.assertEqual(get({}), 401)
        self.assertEqual(get({"X-PMG-Token": "nope"}), 401)
        self.assertEqual(get({"X-PMG-Token": "secret-token"}), 200)
        sent = [h for m, p, h, b in upstream.requests if p.endswith("/models")][0]
        self.assertNotIn("X-Pmg-Token", {k.title(): v for k, v in sent.items()})
        self.assertEqual(urllib.request.urlopen(base + "/health", timeout=5).status, 200)

    def test_audit_log_has_no_memory_text(self):
        auth.audit("remember", door="mcp", chars=12, stored=True)
        auth.audit("auth_denied", door="proxy")
        lines = (auth.config.data_dir() / "audit.log").read_text().splitlines()
        self.assertEqual([json.loads(l)["event"] for l in lines], ["remember", "auth_denied"])


if __name__ == "__main__":
    unittest.main()
