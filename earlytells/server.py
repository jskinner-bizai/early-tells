"""A small local web server. It listens on this computer only, because the match data must stay here."""

from __future__ import annotations

import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import orjson

from .app import WINDOWS, NotFound, Scout

WEB = Path(__file__).resolve().parent.parent / "web"


def make_handler(scout: Scout):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            url = urlsplit(self.path)
            query = {k: v[0] for k, v in parse_qs(url.query).items()}
            try:
                if url.path.startswith("/api/"):
                    self.reply(200, orjson.dumps(self.answer(url.path[5:], query)), "application/json")
                else:
                    self.file(url.path)
            except NotFound as problem:
                self.reply(404, orjson.dumps({"error": str(problem)}), "application/json")
            except (KeyError, ValueError):
                self.reply(400, orjson.dumps({"error": "That request is missing something."}), "application/json")

        @staticmethod
        def answer(name: str, query: dict[str, str]):
            window = int(query.get("window", 15))
            if window not in WINDOWS:
                raise ValueError(window)
            match name:
                case "home":
                    return scout.home(window)
                case "sheet":
                    return scout.sheet(query["team"], query["map"], window)
                case "round":
                    return scout.round(query["id"], window)
                case "practice":
                    return scout.practice(query["team"], query["map"], window)
            raise NotFound("There is nothing at that address.")

        def file(self, path: str):
            target = (WEB / (path.lstrip("/") or "index.html")).resolve()
            if not target.is_relative_to(WEB) or not target.is_file():
                raise NotFound("There is nothing at that address.")
            kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            self.reply(200, target.read_bytes(), "text/javascript" if target.suffix == ".js" else kind)

        def reply(self, status: int, body: bytes, kind: str):
            self.send_response(status)
            self.send_header("Content-Type", kind + ("; charset=utf-8" if kind.startswith(("text", "application/json")) else ""))
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):  # noqa: A002
            pass

    return Handler


def serve(scout: Scout, port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(scout))
