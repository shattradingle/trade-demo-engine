"""Single home for URL, host and e-mail normalisation rules."""

from __future__ import annotations

import re
from urllib.parse import SplitResult, urlsplit, urlunsplit

ALLOWED_SCHEMES = frozenset({"http", "https"})
HOST_RE = re.compile(r"[a-z0-9.-]+")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")


def _http_parts(value: str) -> SplitResult | None:
    """Parse a public http(s) URL, rejecting credentials and odd schemes."""
    text = (value or "").strip()
    if not text:
        return None
    try:
        parsed = urlsplit(text)
    except ValueError:
        return None
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        return None
    if not parsed.hostname or parsed.username or parsed.password:
        return None
    return parsed


def normalize_url(raw: str) -> str:
    """Add a scheme when missing, drop the fragment and reject non-HTTP targets."""
    text = (raw or "").strip()
    if not text:
        return ""
    if "://" not in text:
        text = "https://" + text
    parsed = _http_parts(text)
    if parsed is None:
        return ""
    return urlunsplit((parsed.scheme.lower(), parsed.netloc, parsed.path or "/", parsed.query, ""))


def safe_url(value: str) -> str:
    """Return a trimmed public URL, or an empty string when it is not one."""
    return value.strip() if _http_parts(value) is not None else ""


def normalize_host(value: str) -> str:
    """Reduce a base URL or hostname to a bare lowercase host, or an empty string."""
    text = (value or "").strip().lower()
    text = re.sub(r"^[a-z]+://", "", text)
    text = text.split("/", 1)[0].strip(".")
    if not text or not HOST_RE.fullmatch(text):
        return ""
    return text


def mailto_href(email: str) -> str:
    """Return a mailto link for a plain address, refusing header-injection input."""
    text = (email or "").strip()
    if not text or not EMAIL_RE.fullmatch(text):
        return ""
    return f"mailto:{text}"
