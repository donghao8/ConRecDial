"""DialogueAgent v2.12 local viewer. External wording is strictly opt-in."""
from __future__ import annotations

import argparse
import contextlib
import json
import multiprocessing as mp
import re
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from scripts import HERE, RUN
from scripts.live import RELEASES, SCENES, VALUES
from scripts.llm_config import Settings, add_language
from scripts.provider import ProviderError
from scripts.replay import Replay

STATIC = HERE / "static"
HOST = "127.0.0.1"
OPTIONS = {**VALUES, "none": (None,)}


def check_request(data, valid_ids):
    if not isinstance(data, dict) or set(data) != {"base_id", "scene", "slot", "value", "release"}:
        raise ValueError("Provide all simulation settings.")
    slot = data["slot"]
    if not isinstance(data["base_id"], str) or data["base_id"] not in valid_ids:
        raise ValueError("Choose a viewing history from the controlled dataset.")
    if data["scene"] not in SCENES or not isinstance(slot, str) or slot not in OPTIONS:
        raise ValueError("Invalid viewing scenario or condition type.")
    if data["value"] not in OPTIONS[slot] or isinstance(data["value"], float):
        raise ValueError("Choose a supported value for this condition.")
    if data["release"] not in (("none",) if slot == "none" else RELEASES):
        raise ValueError("Choose when to disclose the condition.")
    return data


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf8")


def worker(conn):
    # The framework imports old modules using their original package paths.
    # Keep those imports and their memory out of the HTTP process.
    sys.dont_write_bytecode = True
    try:
        while conn.poll(600):
            args = conn.recv()
            if args is None:
                break
            try:
                from scripts.live import generate

                def progress(stage, message):
                    conn.send({"type": "progress", "stage": stage, "message": str(message)})

                result = generate(args, progress)
                conn.send({"type": "result", "data": result})
            except Exception as exc:
                traceback.print_exc()
                if isinstance(exc, (FileNotFoundError, ImportError)):
                    message = "A local model, cache or Python dependency is missing. Check the terminal and README. You can still replay saved dialogues."
                else:
                    message = "The simulation did not finish. Check the terminal for errors or try different settings. You can still replay saved dialogues."
                conn.send({"type": "error", "message": message})
    except (EOFError, BrokenPipeError):
        pass
    finally:
        conn.close()


class Simulator:
    def __init__(self):
        self.lock = threading.Lock()
        self.proc = self.conn = None

    def stop(self):
        if self.proc is not None:
            if self.proc.is_alive():
                with contextlib.suppress(OSError):
                    self.conn.send(None)
                self.proc.join(1)
                if self.proc.is_alive():
                    self.proc.terminate()
                    self.proc.join(2)
            self.conn.close()
            self.proc = self.conn = None

    def events(self, params):
        if not self.lock.acquire(blocking=False):
            yield {"type": "error", "message": "Another simulation is running. Please try again shortly."}
            return
        done = False
        try:
            if self.proc is None or not self.proc.is_alive():
                self.stop()
                ctx = mp.get_context("spawn")
                self.conn, child = ctx.Pipe()
                self.proc = ctx.Process(target=worker, args=(child,), daemon=True)
                self.proc.start()
                child.close()
            self.conn.send(params)
            start = time.monotonic()
            while time.monotonic() - start < 300:
                if self.conn.poll(2):
                    event = self.conn.recv()
                    done = event["type"] in ("result", "error")
                    yield event
                    if done:
                        return
                elif not self.proc.is_alive():
                    break
                else:
                    yield {"type": "heartbeat"}
            yield {"type": "error", "message": "The local simulation timed out or was interrupted. Check the dependencies and try again."}
        except (EOFError, OSError):
            yield {"type": "error", "message": "The simulation worker stopped. Start a new simulation."}
        finally:
            if not done:
                self.stop()
            self.lock.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if getattr(self, "command", "") == "POST" or getattr(self, "path", "").startswith("/api/"):
            super().log_message(fmt, *args)

    def headers_for(self, status, mime, size=None):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        if size is not None:
            self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()

    def reply(self, status, data, mime="application/json"):
        body = data if isinstance(data, bytes) else encode(data)
        self.headers_for(status, mime, len(body))
        self.wfile.write(body)

    def local(self):
        host = self.headers.get("Host", "")
        if host not in (f"{HOST}:{self.server.server_port}", f"localhost:{self.server.server_port}") or (
            self.headers.get("Origin") not in (None, "http://" + host)
        ):
            self.reply(403, {"message": "Only same-origin requests from this computer are allowed."})
            return False
        return True

    def do_GET(self):
        if not self.local():
            return
        path = urlsplit(self.path).path
        if path == "/api/cases":
            return self.reply(200, self.server.index)
        if path == "/api/llm":
            return self.reply(200, self.server.llm.public())
        if match := re.fullmatch(r"/api/cases/([0-9a-f]{22})/state", path):
            if match[1] not in self.server.ids:
                return self.reply(404, {"message": "Controlled dialogue not found."})
            try:
                from scripts.user_state import replay_state
                with self.server.history_lock:
                    user = replay_state(match[1])
                return self.reply(200, user)
            except Exception:
                return self.reply(200, {"available": False, "events": []})
        if match := re.fullmatch(r"/api/cases/([0-9a-f]{22})", path):
            try:
                return self.reply(200, self.server.replay.detail(match[1]))
            except KeyError:
                return self.reply(404, {"message": "Controlled dialogue not found."})
            except Exception:
                traceback.print_exc()
                return self.reply(500, {"message": "Could not read the dialogue. Check the local data files."})
        name = "index.html" if path == "/" else path[1:]
        if re.fullmatch(r"[a-z0-9_-]+\.(html|js|css|svg)", name) and (STATIC / name).is_file():
            mime = {"html": "text/html", "js": "text/javascript", "css": "text/css",
                    "svg": "image/svg+xml"}[name.rsplit(".", 1)[1]]
            return self.reply(200, (STATIC / name).read_bytes(), mime)
        self.reply(404, {"message": "Page not found."})

    def do_POST(self):
        if not self.local():
            return
        if self.path not in ("/api/generate", "/api/llm", "/api/llm/test"):
            return self.reply(404, {"message": "Endpoint not found."})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"message": "Send the request body as JSON."})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 12288:
                raise ValueError("Invalid request body length.")
            raw = json.loads(self.rfile.read(size))
            if self.path == "/api/llm/test":
                return self.reply(200, self.server.llm.probe(raw))
            if self.path == "/api/llm":
                return self.reply(200, self.server.llm.save(raw))
            rev = raw.pop('llm_revision', None) if isinstance(raw, dict) else None
            params = check_request(raw, self.server.ids)
            cfg = self.server.llm.for_generation(rev) if rev is not None else None
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            return self.reply(400, {"message": "Check the format of the request body."})
        except (ValueError, ProviderError) as exc:
            return self.reply(400, {"message": str(exc)})
        except OSError:
            return self.reply(500, {"message": "Could not save settings. Check the local configuration directory."})
        self.headers_for(200, "application/x-ndjson")
        try:
            with contextlib.closing(self.server.sim.events(params)) as events:
                for event in events:
                    if event["type"] == "result" and cfg:
                        self.wfile.write(encode({"type": "progress", "stage": 5,
                                               "message": "Generating English dialogue while keeping the original decisions"}) + b"\n")
                        self.wfile.flush()
                        event["data"] = add_language(event["data"], cfg)
                    self.wfile.write(encode(event) + b"\n")
                    self.wfile.flush()
        except (ConnectionError, TimeoutError):
            pass


class DemoHandler(Handler):
    """Serve only the fictional example and the same static assets as the viewer."""

    def do_GET(self):
        path = urlsplit(self.path).path
        if not path.startswith("/api/"):
            return super().do_GET()
        if self.local():
            from scripts.demo import ROUTES
            if path in ROUTES:
                return self.reply(200, ROUTES[path])
            self.reply(404, {"message": "This resource is unavailable in the fictional demo."})

    def do_POST(self):
        if self.local():
            self.reply(405, {"message": "The fictional demo is read-only."})


class LocalServer(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR permits duplicate listeners on a live port.
    allow_reuse_address = sys.platform != 'win32'


def create_server(port=0, *, demo=False):
    if demo:
        return LocalServer((HOST, port), DemoHandler)
    replay = Replay()
    rows = replay.list_cases()
    server = LocalServer((HOST, port), Handler)
    server.replay = replay
    server.index = encode(rows)
    server.ids = {row["id"] for row in rows}
    server.sim = Simulator()
    server.llm = Settings()
    server.history_lock = threading.Lock()
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8212)
    parser.add_argument("--demo", action="store_true", help="Open a fictional example without research data.")
    args = parser.parse_args()
    serve(args.port, demo=args.demo)


def serve(port, *, open_browser=False, demo=False):
    # Fail before opening a browser if the replay export is incomplete.
    required = ("public/controlled/train.jsonl", "public/controlled/dev.jsonl",
                "public/controlled/test.jsonl", "labels/context_index.jsonl",
                "labels/comparisons.jsonl", "candidates/options.jsonl.gz")
    missing = [] if demo else [name for name in required if not (RUN / name).is_file()]
    if missing:
        raise SystemExit("Missing replay files under ../V212/Harness/runs/full/\n  "
                         + "\n  ".join(missing) + "\nSee README.md for the expected layout."
                         + "\nTo preview the interface without the data, run python -B server.py --demo")
    with create_server(port, demo=demo) as server:
        summary = "Fictional demo" if demo else f"{len(server.ids)} controlled dialogues"
        print(f"DialogueAgent v2.12 - {summary}\n"
              f"http://{HOST}:{server.server_port}/    Press Ctrl+C to stop.", flush=True)
        if open_browser:
            import webbrowser
            url = f"http://{HOST}:{server.server_port}/"
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            if not demo:
                server.sim.stop()


if __name__ == "__main__":
    mp.freeze_support()
    main()
