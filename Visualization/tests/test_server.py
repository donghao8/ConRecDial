"""Regression checks for the public distribution. Run from the repository root."""

import base64
import gzip
import json
import re
import sys
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server


class ViewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.create_server()
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(5)

    def request(self, path, method="GET", **headers):
        conn = HTTPConnection(server.HOST, self.httpd.server_port, timeout=10)
        try:
            conn.request(method, path, headers=headers)
            response = conn.getresponse()
            return response.status, response.headers, response.read()
        finally:
            conn.close()

    def test_distribution(self):
        status, headers, body = self.request("/api/cases", **{"Accept-Encoding": "gzip"})
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Encoding"], "gzip")
        rows = json.loads(gzip.decompress(body))
        self.assertEqual(len(rows), 15300)
        self.assertEqual(sum(r["prefix_only"] for r in rows), 70)
        self.assertEqual(sum(r["count"] for r in rows), 125868)
        self.assertEqual(len({r["id"] for r in rows}), len(rows))
        self.assertTrue(all(r["release_name"] == "V26" for r in rows))

    def test_opening(self):
        status, _, body = self.request("/api/cases/v26_00342")
        self.assertEqual(status, 200)
        doc = json.loads(body)
        self.assertTrue(doc["prefix_only"])
        self.assertEqual(doc["offers"], [])
        self.assertEqual(doc["decisions"], [])

    def test_illustrated_case(self):
        status, _, body = self.request("/api/cases/v26_04839")
        self.assertEqual(status, 200)
        doc = json.loads(body)
        cards = {c["id"]: c for c in doc["candidates"]}
        self.assertEqual(len(cards), 100)
        picks = [cards[o["id"]]["title"] for o in doc["offers"]]
        self.assertEqual(picks, ["The International", "Man of Steel"])
        self.assertEqual(doc["prefix_requirements"], {"duration": 120})
        self.assertIn({"turn": 5, "active": {}}, doc["observed_states"])
        self.assertEqual(sum(bool(c["runtime"]) and c["runtime"] <= 120 and
                             not c["runtime_disagreement"] for c in cards.values()), 68)

    def test_read_only(self):
        for path in ("/api/cases", "/", "/api/other"):
            self.assertEqual(self.request(path, method="POST")[0], 405)
        for path in ("/api/cases/v26_99999", "/api/cases/v26_04839/other",
                     "/api/other", "/server.py", "/../README.md", "/records/events.jsonl.gz"):
            self.assertEqual(self.request(path)[0], 404)

    def test_same_origin(self):
        self.assertEqual(self.request("/", Host="example.org")[0], 403)
        self.assertEqual(self.request("/api/cases", Origin="https://example.org")[0], 403)

    def test_assets(self):
        status, headers, page = self.request("/?case=v26_04839&step=4")
        self.assertEqual(status, 200)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        assets = re.findall(r'(?:href|src)="([^"]+)"', page.decode())
        self.assertIn("./app.js", assets)
        for path in assets:
            self.assertTrue(path.startswith("./"), path)
            self.assertEqual(self.request(urljoin("/", path))[0], 200, path)

    def test_offline_reader(self):
        page = (server.DATA / "browse.html").read_bytes()
        body = re.search(rb'<script id="collection" type="application/octet-stream">([^<]+)</script>', page)
        self.assertIsNotNone(body)
        packed = gzip.decompress(base64.b64decode(body[1], validate=True))
        published = b"".join((server.DATA / f).read_bytes() for f in ("dialogues.jsonl", "prefixes.jsonl"))
        self.assertEqual(packed.splitlines(), published.splitlines())


if __name__ == "__main__":
    unittest.main()
