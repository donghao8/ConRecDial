"""Exercise the local HTTP boundary without starting the simulation worker."""

from http.client import HTTPConnection
import json
import threading
import unittest
from unittest.mock import Mock, patch
from scripts import launch

from server import create_server


CASE = "1b63048120df308e00aa54"
PARAMS = dict(base_id=CASE, scene="visit", slot="duration", value=90, release="repair")


class LocalServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = create_server(port=0)
        cls.addClassCleanup(cls.httpd.server_close)
        cls.httpd.sim = Mock(spec=["events"])
        thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join, 5)
        cls.addClassCleanup(cls.httpd.shutdown)

    def request(self, url, payload=None, **headers):
        if payload is not None:
            headers.setdefault("Content-Type", "application/json")
            payload = json.dumps(payload).encode("utf-8")
        conn = HTTPConnection(*self.httpd.server_address, timeout=15)
        try:
            conn.request("GET" if payload is None else "POST", url, payload, headers)
            response = conn.getresponse()
            return response.status, response.headers.get_content_type(), response.read()
        finally:
            conn.close()

    def test_replay_via_http(self):
        self.assertEqual(self.httpd.server_address[0], "127.0.0.1")
        status, mime, body = self.request("/api/cases")
        self.assertEqual((status, mime), (200, "application/json"))
        cases = json.loads(body)
        self.assertEqual(len(cases), 3600)
        summary = next(c for c in cases if c["id"] == CASE)
        self.assertNotIn("turns", summary)
        status, _, body = self.request("/api/cases/" + CASE)
        self.assertEqual(status, 200)
        detail = json.loads(body)
        self.assertEqual({k: detail[k] for k in summary}, summary)
        self.assertEqual(len(detail["turns"]), 9)
        self.assertEqual(len(detail["candidates"]), 100)
        self.assertEqual(self.request("/api/cases/" + "0" * 22)[0], 404)

    def test_double_launch_reuses_active_server(self):
        port = self.httpd.server_port
        url = f"http://127.0.0.1:{port}/"
        with patch.object(launch, "PORT", port), patch.object(launch, "URL", url), \
                patch.object(launch, "serve") as create, \
                patch.object(launch.webbrowser, "open") as open_browser:
            launch.main()
            create.assert_not_called()
            open_browser.assert_called_once_with(url)

    def test_static_files_and_local_origin(self):
        status, mime, body = self.request("/")
        self.assertEqual((status, mime), (200, "text/html"))
        self.assertIn("DialogueAgent", body.decode("utf-8"))
        status, mime, body = self.request("/art.js")
        self.assertEqual((status, mime), (200, "text/javascript"))
        self.assertTrue(body)
        for path in ("/server.py", "/scripts/replay.py", "/config/llm.toml", "/tests/test_flow.mjs", "/replay.py", "/static/art.js", "/data.json"):
            with self.subTest(path=path):
                self.assertEqual(self.request(path)[0], 404)
        self.assertEqual(self.request("/api/cases", Origin="https://example.org")[0], 403)

    def test_reject_invalid_generation_before_starting_worker(self):
        self.httpd.sim.reset_mock()
        for invalid in ({"base_id": "unknown"}, {"value": 60}, {"scene": "other"},
                        {"slot": "format"}, {"release": "none"}, {"extra": True}):
            with self.subTest(invalid=invalid):
                status, _, body = self.request("/api/generate", PARAMS | invalid)
                self.assertEqual(status, 400)
                self.assertTrue(json.loads(body)["message"])
        self.assertEqual(self.request("/api/generate", PARAMS, **{"Content-Type": "text/plain"})[0], 415)
        self.httpd.sim.events.assert_not_called()

    def test_valid_generation_stream_contract(self):
        events = [{"type": "progress", "stage": 1, "message": "Loading"},
                  {"type": "result", "data": {"turns": []}}]
        self.httpd.sim.reset_mock()
        self.httpd.sim.events.return_value = (event for event in events)
        status, mime, body = self.request("/api/generate", PARAMS)
        self.assertEqual((status, mime), (200, "application/x-ndjson"))
        self.assertEqual([json.loads(line) for line in body.splitlines()], events)
        self.httpd.sim.events.assert_called_once_with(PARAMS)


if __name__ == "__main__":
    unittest.main()
