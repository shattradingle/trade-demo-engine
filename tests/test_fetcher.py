"""HTTP client behaviour against a local origin."""

from __future__ import annotations

import pytest

from trade_demo.fetcher import Fetcher, FetcherPool, normalize_url


def test_normalize_url_adds_scheme_and_root_path() -> None:
    assert normalize_url("northgate.example") == "https://northgate.example/"


def test_normalize_url_keeps_query_and_drops_fragment() -> None:
    assert normalize_url("https://a.example/x?y=1#top") == "https://a.example/x?y=1"


@pytest.mark.parametrize(
    "raw",
    ["", "ftp://a.example/file", "file:///etc/passwd", "https://user:pass@a.example/"],
)
def test_normalize_url_rejects_unsafe_targets(raw: str) -> None:
    assert normalize_url(raw) == ""


def test_fetch_reads_a_page(origin: tuple[str, object]) -> None:
    base, _server = origin
    with Fetcher(timeout_s=2) as client:
        result = client.fetch(f"{base}/good")
    assert result.ok is True
    assert result.status == 200
    assert "Leeds Plumbing" in result.html
    assert result.bytes > 100


def test_fetch_reports_http_errors(origin: tuple[str, object]) -> None:
    base, _server = origin
    with Fetcher(timeout_s=2) as client:
        result = client.fetch(f"{base}/missing")
    assert result.ok is False
    assert result.kind == "http"
    assert result.status == 404


def test_fetch_follows_redirects(origin: tuple[str, object]) -> None:
    base, _server = origin
    with Fetcher(timeout_s=2) as client:
        result = client.fetch(f"{base}/redirect")
    assert result.ok is True
    assert result.final_url.endswith("/good")


def test_fetch_detects_a_redirect_loop(origin: tuple[str, object]) -> None:
    base, _server = origin
    with Fetcher(timeout_s=2) as client:
        result = client.fetch(f"{base}/loop")
    assert result.ok is False
    assert "redirect loop" in result.error


def test_redirect_to_a_non_http_scheme_is_refused(origin: tuple[str, object]) -> None:
    base, _server = origin
    with Fetcher(timeout_s=2) as client:
        result = client.fetch(f"{base}/evil")
    assert result.ok is False
    assert "unsupported URL" in result.error


def test_connections_are_reused(origin: tuple[str, object]) -> None:
    base, server = origin
    with Fetcher(timeout_s=2) as client:
        client.fetch(f"{base}/good")
        client.fetch(f"{base}/good")
    assert server.connections == 1


def test_oversized_pages_are_truncated(origin: tuple[str, object]) -> None:
    base, _server = origin
    with Fetcher(timeout_s=2, max_bytes=1024) as client:
        result = client.fetch(f"{base}/big")
    assert result.ok is True
    assert result.bytes == 1024
    assert len(result.html) <= 1024


def test_timeouts_are_values_not_exceptions(origin: tuple[str, object]) -> None:
    base, _server = origin
    with Fetcher(timeout_s=0.1) as client:
        result = client.fetch(f"{base}/slow")
    assert result.ok is False
    assert result.kind == "network"
    assert "timed out" in result.error


def test_empty_url_is_a_missing_site() -> None:
    with Fetcher() as client:
        result = client.fetch("")
    assert result.kind == "missing"
    assert result.ok is False


def test_close_is_idempotent() -> None:
    client = Fetcher()
    client.close()
    client.close()
    assert client._connections == {}


def test_pool_reuses_one_connection_on_one_thread(origin: tuple[str, object]) -> None:
    base, server = origin
    with FetcherPool(timeout_s=2) as pool:
        pool.fetch(f"{base}/good")
        pool.fetch(f"{base}/good")
        assert pool.client_count == 1
    assert server.connections == 1
