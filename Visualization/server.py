"""Read-only, loopback-only viewer for the published ConRecDial files."""

import argparse
import gzip
import json
import re
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "dataset"
RECORDS = HERE / "records"
STATIC = HERE / "static"
HOST = "127.0.0.1"
DEFAULT_PORT = 18226
CASE_ID = re.compile(r"v26_[0-9]{5}")
TYPES = {"html": "text/html", "css": "text/css", "js": "text/javascript", "svg": "image/svg+xml"}


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")


class Explorer:
    """Join public transcripts with saved display annotations by conversation ID."""

    def __init__(self):
        self._transcripts = {}
        self._events = {}
        self._rows = []
        with gzip.open(RECORDS / "movies.jsonl.gz", "rb") as stream:
            self._movies = list(map(json.loads, stream))
        for filename in ("dialogues.jsonl", "prefixes.jsonl"):
            with (DATA / filename).open("rb") as stream:
                for line in stream:
                    record_id = json.loads(line)["id"]
                    if not CASE_ID.fullmatch(record_id) or record_id in self._transcripts:
                        raise ValueError("Invalid or duplicate conversation number.")
                    self._transcripts[record_id] = line
        with gzip.open(RECORDS / "events.jsonl.gz", "rb") as stream:
            for line in stream:
                event = json.loads(line)
                key = event["id"]
                if key not in self._transcripts or key in self._events:
                    raise ValueError("Unmatched or duplicate display record.")
                doc = json.loads(self._transcripts[key])
                if len(event["offer_cards"]) != len(doc["offers"]):
                    raise ValueError(f"Unmatched offer in {key}.")
                if len(event["cards"]) != 100 or any(
                    not 0 <= n < len(self._movies) for n in event["cards"]
                ):
                    raise ValueError(f"Invalid movie reference in {key}.")
                self._events[key] = line
                self._rows.append({
                    "id": key, "version": "26", "release_name": "V26",
                    "split": doc["split"], "scene": doc["scene"], "expression": doc["expression"],
                    "count": len(doc["turns"]), "prefix_turns": doc["prefix_turns"],
                    "terminal": doc["terminal"], "outcome": doc["terminal"],
                    "prefix_only": doc["terminal"] == "no_calibration",
                    **{field: event[field] for field in ("slot", "value", "semantic", "disclosure", "update")},
                })
        if len(self._events) != 15300 or self._events.keys() != self._transcripts.keys():
            raise ValueError("Incomplete V26 data. Use the dataset and viewer from the same download.")
        self._index = {row["id"]: row for row in self._rows}

    def list_cases(self):
        return [row.copy() for row in self._rows]

    def movie_cards(self):
        """Movie metadata shared by the static replay records."""
        return self._movies

    def detail(self, key, *, compact=False):
        doc = json.loads(self._transcripts[key])
        event = json.loads(self._events[key])
        doc.update(self._index[key])
        doc["questions"] = event["questions"]
        doc["decisions"] = event["decisions"]
        doc["candidates"] = event["cards"] if compact else [
            dict(self._movies[n], position=i, id=f"M{i:03d}", work=f"M{i:03d}", edition=f"E{i:03d}")
            for i, n in enumerate(event["cards"], 1)
        ]
        for offer, label in zip(doc["offers"], event["offer_cards"], strict=True):
            offer.update(id=label, work=label, edition="E" + label[1:])
        return doc


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, mime="application/json", compressed=False):
        body = data if isinstance(data, bytes) else encode(data)
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if compressed:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except ConnectionError:
                pass

    def do_GET(self):
        port = self.server.server_port
        host = self.headers.get("Host", "")
        if host not in (f"{HOST}:{port}", f"localhost:{port}") or (
            self.headers.get("Origin") not in (None, "http://" + host)
        ):
            return self.reply(403, {"message": "Use the local viewer address."})
        path = urlsplit(self.path).path
        if path == "/api/cases":
            if "gzip" in self.headers.get("Accept-Encoding", "").lower().split(", "):
                return self.reply(200, self.server.compressed, compressed=True)
            return self.reply(200, self.server.index)
        if path.startswith("/api/cases/"):
            key = path.removeprefix("/api/cases/")
            if CASE_ID.fullmatch(key) and key in self.server.ids:
                return self.reply(200, self.server.replay.detail(key))
            return self.reply(404, {"message": "Dialogue not found."})
        name = "index.html" if path == "/" else path[1:]
        if name in self.server.assets:
            return self.reply(200, *self.server.assets[name])
        self.reply(404, {"message": "Page not found."})

    do_HEAD = do_GET

    def do_POST(self):
        self.reply(405, {"message": "This viewer is read-only."})


class LocalServer(ThreadingHTTPServer):
    allow_reuse_address = sys.platform != "win32"


def create_server(port=0):
    explorer = Explorer()
    rows = explorer.list_cases()
    assets = {}
    for path in STATIC.iterdir():
        if (re.fullmatch(r"[a-z0-9_-]+\.(html|js|css|svg)", path.name)
                and path.is_file() and not path.is_symlink()):
            assets[path.name] = (path.read_bytes(), TYPES[path.suffix[1:]])
    if "index.html" not in assets:
        raise FileNotFoundError("Missing Visualization/static/index.html.")
    server = LocalServer((HOST, port), Handler)
    server.replay = explorer
    server.assets = assets
    server.ids = {row["id"] for row in rows}
    server.index = encode(rows)
    server.compressed = gzip.compress(server.index, compresslevel=3, mtime=0)
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Set to 0 for a free local port.")
    parser.add_argument("--open", action="store_true", help="Open the viewer in your default browser.")
    args = parser.parse_args()
    try:
        server = create_server(args.port)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f"Cannot open the viewer. {exc}\nCheck the download or try --port 0.\n")
    with server:
        url = f"http://{HOST}:{server.server_port}/"
        print(f"ConRecDial V26 | {len(server.ids):,} records | {url}\nPress Ctrl+C to stop.", flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
