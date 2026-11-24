"""Shared host, URL and e-mail normalisation rules."""

from __future__ import annotations

import pytest

from trade_demo.normalize import mailto_href, normalize_host, safe_url


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://Previews.Example.com/path", "previews.example.com"),
        ("demo.example.", "demo.example"),
        ("  demo.example  ", "demo.example"),
        ("", ""),
        ("not a host!", ""),
    ],
)
def test_normalize_host(raw: str, expected: str) -> None:
    assert normalize_host(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "javascript:alert(1)",
        "file:///etc/passwd",
        "https://user:pass@a.example/",
        "ftp://a.example",
    ],
)
def test_safe_url_rejects_unsafe_targets(raw: str) -> None:
    assert safe_url(raw) == ""


def test_safe_url_keeps_a_plain_public_page() -> None:
    assert safe_url(" https://a.example/page ") == "https://a.example/page"


@pytest.mark.parametrize(
    "raw",
    ["", "plainaddress", "a@b", "a@b.example\r\nBcc: victim@example.com", "a b@example.com"],
)
def test_mailto_href_rejects_invalid_addresses(raw: str) -> None:
    assert mailto_href(raw) == ""


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("hello@northgate.example", "mailto:hello@northgate.example"),
        (" quote@example.com ", "mailto:quote@example.com"),
    ],
)
def test_mailto_href_accepts_plain_addresses(raw: str, expected: str) -> None:
    assert mailto_href(raw) == expected
