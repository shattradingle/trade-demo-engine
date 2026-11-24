"""Shared hermetic fixtures: a local HTTP origin and ready-made leads."""

from __future__ import annotations

import contextlib
import threading
import time
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from trade_demo.models import Lead

GOOD_HTML = """<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Leeds Plumbing and Heating</title>
<meta name="description" content="Local plumbing and heating work across Leeds.">
<script type="application/ld+json">{"@type":"LocalBusiness","name":"Leeds Plumbing"}</script>
</head>
<body>
<h1>Leeds Plumbing and Heating</h1>
<a href="tel:+441134960000">Call 0113 496 0000</a>
<form><input name="postcode"><button>Get a quote</button></form>
<p>PLENTY OF COPY. Local plumbing and heating work across Leeds, including leaks, boilers,
blocked drains and bathroom fitting. Call with the job and get a clear price before any
work starts. The same engineer who quotes the job carries it out, and the area is left
clean afterwards. Covering the city centre and the surrounding neighbourhoods.</p>
</body>
</html>
"""

OLD_HTML = """<!doctype html>
<html>
<head><title>Old Trade Site</title></head>
<body><h1>Old Trade Site</h1><p>Tiny page.</p></body>
</html>
"""


class _Origin(ThreadingHTTPServer):
    daemon_threads = True
    connections = 0
    hits = 0
    active: int
    max_active: int
    lock: threading.Lock
    barrier: threading.Barrier


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: _Origin

    def setup(self) -> None:
        super().setup()
        self.server.connections += 1

    def handle_one_request(self) -> None:
        try:
            super().handle_one_request()
        except (ConnectionResetError, BrokenPipeError):
            self.close_connection = True

    def finish(self) -> None:
        try:
            super().finish()
        except OSError:
            return

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send(
        self, status: int, body: bytes, content_type: str = "text/html; charset=utf-8"
    ) -> None:
        try:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            return

    def _sync(self) -> None:
        server = self.server
        with server.lock:
            server.active += 1
            server.max_active = max(server.max_active, server.active)
        try:
            with contextlib.suppress(threading.BrokenBarrierError):
                server.barrier.wait()
            self._send(200, GOOD_HTML.encode())
        finally:
            with server.lock:
                server.active -= 1

    def do_GET(self) -> None:
        self.server.hits += 1
        path = self.path.split("?", 1)[0]
        if path == "/sync":
            self._sync()
        elif path == "/good":
            self._send(200, GOOD_HTML.encode())
        elif path == "/old":
            self._send(200, OLD_HTML.encode())
        elif path == "/big":
            payload = b"<html><body>" + b"x" * 210_000 + b"</body></html>"
            self._send(200, payload)
        elif path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/good")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif path == "/evil":
            self.send_response(302)
            self.send_header("Location", "file:///etc/passwd")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif path == "/loop":
            self.send_response(302)
            self.send_header("Location", "/loop")
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif path == "/slow":
            time.sleep(0.4)
            self._send(200, GOOD_HTML.encode())
        elif path == "/forbidden":
            self._send(403, b"no")
        else:
            self._send(404, b"not found")


@pytest.fixture
def origin() -> Iterator[tuple[str, _Origin]]:
    server = _Origin(("127.0.0.1", 0), _Handler)
    server.active = 0
    server.max_active = 0
    server.lock = threading.Lock()
    server.barrier = threading.Barrier(2, timeout=5)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    try:
        yield f"http://{host}:{port}", server
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@pytest.fixture
def lead() -> Lead:
    return Lead(
        name="Northgate Plumbing",
        trade="plumber",
        area="Leeds LS1",
        phone="0113 496 0000",
        email="hello@northgate.example",
        website="https://northgate.example",
        address="4 Northgate",
        postcode="LS1 4AB",
    )
