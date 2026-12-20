"""Offline protocol tests. Every request terminates at a loopback HTTP stub."""

import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest
from unittest.mock import patch

from scripts.provider import ProviderError, invoke, validate_endpoint


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.path, self.headers, data))
        status, response = self.server.response
        raw = response if isinstance(response, bytes) else json.dumps(response).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if 300 <= status < 400:
            self.send_header("Location", "/redirected")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


class ProviderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
        cls.addClassCleanup(cls.stub.server_close)
        t = threading.Thread(target=cls.stub.serve_forever, daemon=True)
        t.start()
        cls.addClassCleanup(t.join, 5)
        cls.addClassCleanup(cls.stub.shutdown)
        cls.origin = f"http://127.0.0.1:{cls.stub.server_port}"

    def setUp(self):
        self.stub.calls = []
        self.stub.response = 200, {"choices": [{"message": {"content": "  \u5df2\u6536\u5230  "}}]}
        self.cfg = dict(protocol="chat", base_url=self.origin, model="demo", api_key="mock-key",
                        temperature=0.2, max_tokens=250, timeout=3, private="never-send")

    def test_urls(self):
        self.assertEqual(validate_endpoint("chat", "http://localhost:11434/v1/"),
                         "http://localhost:11434/v1/chat/completions")
        self.assertEqual(validate_endpoint("responses", "http://[::1]/proxy/v1/responses/"),
                         "http://[::1]/proxy/v1/responses")
        self.assertEqual(validate_endpoint("anthropic", "https://example.org"),
                         "https://example.org/v1/messages")
        for url in ("http://example.org", "https://user:secret@example.org/v1",
                    "https://example.org/v1?key=secret", "https://example.org/v1#secret",
                    "https://example.org/v1/messages", "file:///tmp", "https://example.org:0",
                    "https://example.org:99999", "https://[bad", "http://localhost.example.org"):
            with self.subTest(url=url), self.assertRaises(ProviderError) as caught:
                validate_endpoint("chat", url)
            self.assertNotIn("secret", str(caught.exception))

    def test_local_chat(self):
        cfg = self.cfg | {"api_key": ""}
        self.assertEqual(invoke(cfg, "\u7cfb\u7edf", "\u4f60\u597d"), "\u5df2\u6536\u5230")
        path, headers, body = self.stub.calls[-1]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertNotIn("Authorization", headers)
        self.assertEqual(body, {"model": "demo", "temperature": .2, "max_tokens": 250,
                                "messages": [{"role": "system", "content": "\u7cfb\u7edf"},
                                             {"role": "user", "content": "\u4f60\u597d"}]})

    def test_openai_chat_using_loopback_transport(self):
        cfg = self.cfg | {"base_url": "https://api.openai.com/v1/chat/completions", "temperature": None}
        with patch.object(http.client, "HTTPSConnection",
                          return_value=http.client.HTTPConnection(*self.stub.server_address, timeout=3)):
            self.assertEqual(invoke(cfg, "system", "probe", probe=True), "\u5df2\u6536\u5230")
        path, headers, body = self.stub.calls[-1]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer mock-key")
        self.assertNotIn("max_tokens", body)
        self.assertNotIn("temperature", body)
        self.assertEqual(body["max_completion_tokens"], 64)

    def test_responses(self):
        self.stub.response = 200, {"output": [
            {"type": "reasoning", "content": [{"type": "output_text", "text": "ignored"}]},
            {"type": "message", "content": [{"type": "output_text", "text": "Hello"}]},
        ]}
        cfg = self.cfg | {"protocol": "responses", "base_url": self.origin + "/v1/responses"}
        self.assertEqual(invoke(cfg, "S", "P"), "Hello")
        path, headers, body = self.stub.calls[-1]
        self.assertEqual(path, "/v1/responses")
        self.assertEqual(headers["Authorization"], "Bearer mock-key")
        self.assertEqual(body, dict(model="demo", temperature=.2, instructions="S", input="P",
                                    store=False, max_output_tokens=250))

    def test_anthropic(self):
        self.stub.response = 200, {"content": [{"type": "thinking", "text": "ignored"},
                                               {"type": "text", "text": "\u4f60\u597d"}]}
        self.assertEqual(invoke(self.cfg | {"protocol": "anthropic"}, "S", "P"), "\u4f60\u597d")
        path, headers, body = self.stub.calls[-1]
        self.assertEqual(path, "/v1/messages")
        self.assertEqual(headers["x-api-key"], "mock-key")
        self.assertEqual(headers["anthropic-version"], "2023-06-01")
        self.assertNotIn("Authorization", headers)
        self.assertEqual(body, dict(model="demo", temperature=.2, system="S", max_tokens=250,
                                    messages=[dict(role="user", content="P")]))

    def test_safe_failures_and_no_redirects(self):
        for status, response in ((307, b"mock-key"), (401, b"mock-key"), (500, b"mock-key"),
                                 (200, b"mock-key"), (200, {"error": {"message": "mock-key"}}),
                                 (200, {"choices": []})):
            self.stub.calls.clear()
            self.stub.response = status, response
            with self.subTest(status=status), self.assertRaises(ProviderError) as caught:
                invoke(self.cfg, "S", "P")
            self.assertEqual(len(self.stub.calls), 1)
            self.assertNotIn("mock-key", str(caught.exception))
            self.assertRegex(str(caught.exception), r"^[A-Z][A-Za-z ]+")

    def test_invalid_config_makes_no_requests(self):
        for change in ({"protocol": "unsupported"}, {"timeout": 0}, {"max_tokens": -1},
                       {"temperature": float("nan")}, {"api_key": "wrong\nkey"}):
            with self.subTest(change=change), self.assertRaises(ProviderError):
                invoke(self.cfg | change, "S", "P")
        self.assertEqual(self.stub.calls, [])


if __name__ == "__main__":
    unittest.main()
