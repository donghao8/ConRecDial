"""End-to-end settings and wording tests using only two loopback listeners.

The app reads a temporary TOML directory. The language endpoint is a local stub
and the expensive simulation is replaced by an already public V2.12 dialogue.
"""
from copy import deepcopy
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import tomllib
import unittest
from unittest.mock import Mock, patch

from scripts import llm_config
import server


DEMO_KEY = "TEST-ONLY-credential-2R7"
PARAMS = dict(base_id="1b63048120df308e00aa54", scene="visit", slot="duration",
              value=90, release="repair")


class LanguageStub(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.path, self.headers.get("Authorization"), body))
        status = 200
        if self.server.mode == "error":
            status, reply = 401, {"error": {"message": f"secret response: {DEMO_KEY}"}}
        else:
            prompt = body["messages"][-1]["content"]
            if prompt.startswith("{"):
                dialogue = json.loads(prompt)
                if self.server.mode == "wrong":
                    dialogue["turns"][4]["text"] = "I have at least 500 minutes."
                else:
                    dialogue["turns"][0]["text"] = dialogue["turns"][0]["text"].replace(
                        "What movie", "Which movie")
                text = json.dumps(dialogue)
            else:
                text = "OK"
            reply = {"choices": [{"message": {"content": text}}]}
        raw = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


class ModelAPITests(unittest.TestCase):
    @classmethod
    def _serve(cls, listener):
        cls.addClassCleanup(listener.server_close)
        thread = threading.Thread(target=listener.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join, 5)
        cls.addClassCleanup(listener.shutdown)
        return listener

    @classmethod
    def setUpClass(cls):
        cls.stub = cls._serve(ThreadingHTTPServer(("127.0.0.1", 0), LanguageStub))
        cls.local = f"http://127.0.0.1:{cls.stub.server_port}/v1"
        # Patch the constructor itself so no default TOML or credential is read.
        with patch.object(server, "Settings", return_value=None):
            app = server.create_server(port=0)
        cls.original = app.replay.detail(PARAMS["base_id"])
        app.sim = Mock(spec=["events"])
        app.sim.events.side_effect = lambda params: (
            event for event in [{"type": "result", "data": deepcopy(cls.original)}]
        )
        cls.app = cls._serve(app)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "llm.toml").write_text(
            f'enabled = false\nbase_url = "{self.local}"\n', encoding="utf-8"
        )
        self.app.llm = llm_config.Settings(self.root)
        self.stub.calls = []
        self.stub.mode = "ok"
        self.current = self.request("/api/llm")
        self.form = dict(protocol="chat", base_url=self.local, model="test-model",
                         revision=self.current["revision"], api_key=DEMO_KEY, enabled=True,
                         remember=False, max_tokens=1024, timeout=5, temperature=None)

    def request(self, path, payload=None, *, expected=200, origin=None):
        conn = http.client.HTTPConnection(*self.app.server_address, timeout=10)
        headers = {"Content-Type": "application/json"}
        if origin:
            headers["Origin"] = origin
        try:
            body = None if payload is None else json.dumps(payload).encode()
            conn.request("GET" if body is None else "POST", path, body, headers)
            response = conn.getresponse()
            raw = response.read()
            self.assertEqual(response.status, expected)
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            self.assertNotIn(DEMO_KEY.encode(), raw)
            self.assertNotIn(b"secret response:", raw)
            if response.headers.get_content_type() == "application/x-ndjson":
                return [json.loads(line) for line in raw.splitlines()]
            return json.loads(raw)
        finally:
            conn.close()

    def test_probe_without_writes_or_cross_origin_requests(self):
        self.assertEqual(self.app.server_address[0], "127.0.0.1")
        self.assertFalse(self.current["enabled"])
        self.assertFalse(self.current["has_key"])
        self.request("/api/llm/test", self.form, expected=403, origin="http://localhost:1")
        self.assertFalse(self.stub.calls)
        self.request("/api/llm/test", self.form)
        path, auth, sent = self.stub.calls[0]
        self.assertEqual((path, auth), ("/v1/chat/completions", f"Bearer {DEMO_KEY}"))
        self.assertNotIn("turns", json.dumps(sent))
        self.stub.mode = "error"
        self.request("/api/llm/test", self.form, expected=400)
        self.assertEqual(self.request("/api/llm"), self.current)
        self.assertEqual([p.name for p in self.root.iterdir()], ["llm.toml"])

    def test_session_key_and_binding(self):
        saved = self.request("/api/llm", self.form)
        self.assertTrue(saved["has_key"])
        self.assertEqual(saved["key_mode"], "session")
        self.assertNotEqual(saved["revision"], self.current["revision"])
        self.assertEqual(saved, self.request("/api/llm"))
        self.assertNotIn("api_key", saved)
        self.assertNotIn(DEMO_KEY, self.app.llm.file.read_text(encoding="utf-8"))
        self.request("/api/llm", self.form, expected=400)  # stale form
        for change in ({"base_url": self.local + "/other"}, {"protocol": "responses"}):
            for path in ("/api/llm", "/api/llm/test"):
                self.request(path, saved | change, expected=400)
        self.assertFalse(self.stub.calls)
        self.assertEqual(self.request("/api/llm"), saved)
        self.app.llm = llm_config.Settings(self.root)
        restarted = self.request("/api/llm")
        self.assertFalse(restarted["enabled"])
        self.assertFalse(restarted["has_key"])

    @unittest.skipUnless(llm_config.win32crypt, "Windows DPAPI unavailable")
    def test_windows_key_recovery_is_bound_to_endpoint(self):
        saved = self.request("/api/llm", self.form | {"remember": True})
        self.assertEqual(saved["key_mode"], "windows")
        self.assertNotIn("protected_key", saved)
        path = self.app.llm.file
        text = path.read_text(encoding="utf-8")
        self.assertNotIn(DEMO_KEY, text)
        self.assertTrue(tomllib.loads(text)["protected_key"])
        self.app.llm = llm_config.Settings(self.root)
        restored = self.request("/api/llm")
        self.assertTrue(restored["has_key"])
        self.request("/api/llm/test", restored)
        self.assertEqual(self.stub.calls[-1][1], f"Bearer {DEMO_KEY}")
        path.write_text(text.replace(self.local, self.local + "/other"), encoding="utf-8")
        self.app.llm = llm_config.Settings(self.root)
        changed = self.request("/api/llm")
        self.assertFalse(changed["enabled"])
        self.assertFalse(changed["has_key"])

    def test_revision_required_and_only_dialogue_sent(self):
        rev = self.request("/api/llm", self.form)["revision"]
        plain = self.request("/api/generate", PARAMS)
        self.assertEqual(plain[-1]["data"], self.original)
        self.request("/api/generate", PARAMS | {"llm_revision": "obsolete"}, expected=400)
        self.assertFalse(self.stub.calls)
        events = self.request("/api/generate", PARAMS | {"llm_revision": rev})
        self.assertEqual(events[-1]["type"], "result")
        result = events[-1]["data"]
        self.assertTrue(result["llm"]["used"])
        self.assertEqual(result["reference_turns"], self.original["turns"])
        self.assertNotEqual(result["turns"][0], self.original["turns"][0])
        self.assertEqual(result["decisions"], self.original["decisions"])
        self.assertEqual(len(self.stub.calls), 1)
        sent = self.stub.calls[0][2]
        self.assertEqual(json.loads(sent["messages"][-1]["content"]), {"turns": self.original["turns"]})
        self.assertNotIn(PARAMS["base_id"], json.dumps(sent))
        self.app.sim.events.assert_called_with(PARAMS)

    def test_remote_or_validation_failure_keeps_original(self):
        rev = self.request("/api/llm", self.form)["revision"]
        for mode in ("error", "wrong"):
            self.stub.mode = mode
            events = self.request("/api/generate", PARAMS | {"llm_revision": rev})
            result = events[-1]["data"]
            details = result.pop("llm")
            self.assertFalse(details["used"])
            self.assertTrue(details["warning"])
            self.assertEqual(result, self.original)


if __name__ == "__main__":
    unittest.main()
