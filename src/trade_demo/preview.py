"""Read-only local preview server for a bundle directory."""

from __future__ import annotations

import os
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PREVIEW_LOG_ENV = "TRADE_DEMO_LOG"


class BundleHandler(SimpleHTTPRequestHandler):
    """GET/HEAD only, no directory listing, nothing writable."""

    server_version = "trade-demo-preview/1.0"

    def __init__(self, *args: object, directory: str, root: Path, **kwargs: object) -> None:
        self.root = root
        super().__init__(*args, directory=directory, **kwargs)  # type: ignore[arg-type]

    def _outside_root(self) -> bool:
        translated = Path(self.translate_path(self.path)).resolve()
        try:
            translated.relative_to(self.root.resolve())
        except ValueError:
            return True
        return False

    def _allowed(self) -> bool:
        if self._outside_root():
            self.send_error(404)
            return False
        return True

    def do_GET(self) -> None:
        if self._allowed():
            super().do_GET()

    def do_HEAD(self) -> None:
        if self._allowed():
            super().do_HEAD()

    def do_POST(self) -> None:
        self.send_error(405, "preview is read-only")

    do_PUT = do_POST
    do_DELETE = do_POST
    do_PATCH = do_POST

    def list_directory(self, path: str) -> None:
        self.send_error(404)

    def log_message(self, fmt: str, *args: object) -> None:
        if os.environ.get(PREVIEW_LOG_ENV):
            super().log_message(fmt, *args)


def make_server(
    directory: Path | str, host: str = "127.0.0.1", port: int = 0
) -> ThreadingHTTPServer:
    root = Path(directory).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    handler = partial(BundleHandler, directory=str(root), root=root)
    return ThreadingHTTPServer((host, port), handler)


def serve(directory: Path | str, host: str = "127.0.0.1", port: int = 8787) -> None:
    server = make_server(directory, host=host, port=port)
    hostname, bound_port = server.server_address[:2]
    print(f"serving {Path(directory).expanduser().resolve()} read-only")
    print(f"http://{hostname}:{bound_port}/")
    print("Ctrl-C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped.")
    finally:
        server.server_close()
