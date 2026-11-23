"""Read-only preview server behaviour."""

from __future__ import annotations

import http.client
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

from trade_demo.preview import make_server


@pytest.fixture
def preview(tmp_path: Path) -> Iterator[tuple[str, int, Path]]:
    root = tmp_path / "bundles"
    bundle = root / "northgate"
    bundle.mkdir(parents=True)
    (bundle / "index.html").write_text("<h1>Northgate preview</h1>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("private", encoding="utf-8")
    server = make_server(root)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    try:
        yield host, port, root
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_serves_a_bundle(preview: tuple[str, int, Path]) -> None:
    host, port, _root = preview
    with urllib.request.urlopen(f"http://{host}:{port}/northgate/", timeout=2) as response:
        assert response.status == 200
        assert "Northgate preview" in response.read().decode()


def test_directory_listing_is_disabled(preview: tuple[str, int, Path]) -> None:
    host, port, _root = preview
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        urllib.request.urlopen(f"http://{host}:{port}/", timeout=2)
    assert excinfo.value.code == 404


def test_writes_are_rejected(preview: tuple[str, int, Path]) -> None:
    host, port, _root = preview
    request = urllib.request.Request(f"http://{host}:{port}/northgate/", data=b"x", method="POST")
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        urllib.request.urlopen(request, timeout=2)
    assert excinfo.value.code == 405


def test_path_traversal_is_blocked(preview: tuple[str, int, Path]) -> None:
    host, port, _root = preview
    connection = http.client.HTTPConnection(host, port, timeout=2)
    connection.request("GET", "/../secret.txt")
    response = connection.getresponse()
    assert response.status == 404
    connection.close()
