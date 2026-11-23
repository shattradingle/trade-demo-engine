"""Small HTTP client with per-host connection reuse and bounded reads."""

from __future__ import annotations

import http.client
import ssl
import time
from urllib.parse import urljoin, urlsplit, urlunsplit

from .models import SiteCheck

REDIRECT_CODES = frozenset({301, 302, 303, 307, 308})


def normalize_url(raw: str) -> str:
    """Add a scheme when missing and reject anything that is not plain HTTP."""
    text = (raw or "").strip()
    if not text:
        return ""
    if "://" not in text:
        text = "https://" + text
    parsed = urlsplit(text)
    if parsed.scheme.lower() not in {"http", "https"}:
        return ""
    if not parsed.hostname or parsed.username or parsed.password:
        return ""
    return urlunsplit((parsed.scheme.lower(), parsed.netloc, parsed.path or "/", parsed.query, ""))


class Fetcher:
    """Fetch homepages, reusing one TCP/TLS connection per origin."""

    def __init__(
        self,
        timeout_s: float = 5.0,
        max_bytes: int = 400_000,
        user_agent: str = "trade-demo-engine/1.0",
        max_redirects: int = 5,
    ) -> None:
        self.timeout_s = max(0.05, float(timeout_s))
        self.max_bytes = max(1024, int(max_bytes))
        self.user_agent = user_agent
        self.max_redirects = max(0, int(max_redirects))
        self._connections: dict[tuple[str, str, int], http.client.HTTPConnection] = {}
        self._ssl_context = ssl.create_default_context()

    def __enter__(self) -> Fetcher:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        for connection in self._connections.values():
            connection.close()
        self._connections.clear()

    def _connection(self, scheme: str, host: str, port: int) -> http.client.HTTPConnection:
        key = (scheme, host, port)
        connection = self._connections.get(key)
        if connection is None:
            if scheme == "https":
                connection = http.client.HTTPSConnection(
                    host, port, timeout=self.timeout_s, context=self._ssl_context
                )
            else:
                connection = http.client.HTTPConnection(host, port, timeout=self.timeout_s)
            self._connections[key] = connection
        return connection

    def _drop(self, key: tuple[str, str, int]) -> None:
        connection = self._connections.pop(key, None)
        if connection is not None:
            connection.close()

    def _fail(
        self, url: str, kind: str, error: str, started: float, status: int | None = None
    ) -> SiteCheck:
        return SiteCheck(
            url=url,
            kind=kind,
            status=status,
            error=error[:300],
            elapsed_ms=int((time.monotonic() - started) * 1000),
        )

    def fetch(self, raw_url: str) -> SiteCheck:
        """Return a SiteCheck; network and TLS failures are values, not exceptions."""
        started = time.monotonic()
        target = normalize_url(raw_url)
        if not target:
            return SiteCheck(kind="missing", error="no usable website URL")

        seen: set[str] = set()
        while len(seen) <= self.max_redirects:
            if target in seen:
                return self._fail(target, "network", "redirect loop", started)
            seen.add(target)
            parsed = urlsplit(target)
            scheme = parsed.scheme.lower()
            host = parsed.hostname or ""
            port = parsed.port or (443 if scheme == "https" else 80)
            key = (scheme, host, port)
            path = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
            try:
                connection = self._connection(scheme, host, port)
                connection.request(
                    "GET",
                    path,
                    headers={
                        "User-Agent": self.user_agent,
                        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1",
                        "Accept-Language": "en-GB,en;q=0.8",
                        "Connection": "keep-alive",
                    },
                )
                response = connection.getresponse()
                body = response.read(self.max_bytes + 1)
            except ssl.SSLCertVerificationError as exc:
                self._drop(key)
                return self._fail(
                    target, "ssl", f"certificate rejected: {exc.verify_message}", started
                )
            except ssl.SSLError as exc:
                self._drop(key)
                return self._fail(target, "ssl", f"TLS failure: {exc}", started)
            except TimeoutError:
                self._drop(key)
                return self._fail(target, "network", "timed out", started)
            except (OSError, http.client.HTTPException, ValueError) as exc:
                self._drop(key)
                return self._fail(target, "network", f"{type(exc).__name__}: {exc}", started)

            status = int(response.status)
            location = response.getheader("Location") or ""
            if status in REDIRECT_CODES and location:
                if response.will_close:
                    self._drop(key)
                redirected = normalize_url(urljoin(target, location))
                if not redirected:
                    return self._fail(target, "network", "redirect to an unsupported URL", started)
                target = redirected
                continue
            if response.will_close:
                self._drop(key)
            if status >= 400:
                return self._fail(target, "http", f"HTTP {status}", started, status=status)
            if len(body) > self.max_bytes:
                self._drop(key)
            truncated = body[: self.max_bytes]
            return SiteCheck(
                url=target,
                ok=True,
                kind="ok",
                status=status,
                final_url=target,
                elapsed_ms=int((time.monotonic() - started) * 1000),
                bytes=len(truncated),
                html=self._decode(truncated, response.headers.get_content_charset()),
            )
        return self._fail(target, "network", "too many redirects", started)

    @staticmethod
    def _decode(body: bytes, charset: str | None) -> str:
        encoding = (charset or "utf-8").strip() or "utf-8"
        try:
            return body.decode(encoding, errors="replace")
        except LookupError:
            return body.decode("utf-8", errors="replace")
