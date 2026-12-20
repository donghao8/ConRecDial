"""Test the read-only fictional viewer with only Python's standard library."""
from http.client import HTTPConnection
import json
import threading
import unittest
from unittest.mock import patch

import server


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(server, "Replay", side_effect=AssertionError), \
                patch.object(server, "Settings", side_effect=AssertionError):
            cls.httpd = server.create_server(demo=True)
        cls.addClassCleanup(cls.httpd.server_close)
        thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join, 5)
        cls.addClassCleanup(cls.httpd.shutdown)

    def request(self, path, status=200, method="GET"):
        connection = HTTPConnection(*self.httpd.server_address, timeout=5)
        try:
            connection.request(method, path)
            response = connection.getresponse()
            self.assertEqual(response.status, status)
            return json.loads(response.read())
        finally:
            connection.close()

    def test_runtime_switch(self):
        case, = self.request("/api/cases")
        self.assertTrue(case["fictional"])
        path = "/api/cases/" + case["id"]
        record = self.request(path)
        self.assertEqual(len(record["turns"]), case["count"])
        self.assertIn("90 minutes", record["turns"][case["disclosure"] - 1]["text"])
        first, second = record["decisions"]
        self.assertEqual((first["turn"], second["turn"]), (4, 6))
        self.assertEqual(first["actual"], second["masked"])
        films = {film["id"]: film["runtime"] for film in record["candidates"]}
        self.assertGreater(films[first["actual"]["id"]], case["value"])
        self.assertLessEqual(films[second["actual"]["id"]], case["value"])
        state = self.request(path + "/state")
        self.assertFalse(state["available"])
        self.assertEqual([u["facts"]["runtime"] for u in state["updates"]], [112, 78])

    def test_research_and_model_endpoints_are_disabled(self):
        self.request("/api/llm", 404)
        self.request("/api/cases/" + "0" * 22 + "/state", 404)
        for path in ("/api/llm", "/api/llm/test", "/api/generate"):
            self.request(path, 405, "POST")
