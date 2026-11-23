"""Read-only homepage inspection: fetch, parse and turn gaps into findings."""

from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser

from .config import Settings
from .fetcher import Fetcher
from .models import AuditReport, Check, Lead, SiteCheck
from .scoring import compute_scores


@dataclass(frozen=True, slots=True)
class PageFacts:
    """The subset of DOM facts the scoring model actually uses."""

    title: str = ""
    meta_description: str = ""
    h1_count: int = 0
    has_viewport: bool = False
    has_tel_link: bool = False
    has_schema: bool = False
    has_form: bool = False
    text_length: int = 0


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.meta_description = ""
        self.h1_count = 0
        self.has_viewport = False
        self.has_tel_link = False
        self.has_schema = False
        self.has_form = False
        self.text_length = 0
        self._in_title = False
        self._in_h1 = 0
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): (value or "") for key, value in attrs}
        if tag in {"script", "style"}:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        elif tag == "h1":
            self._in_h1 += 1
            self.h1_count += 1
        elif tag == "meta":
            name = values.get("name", "").lower()
            content = values.get("content", "")
            if name == "viewport" and "width=device-width" in content.replace(" ", "").lower():
                self.has_viewport = True
            elif name == "description" and content.strip():
                self.meta_description = content.strip()
        elif tag == "a" and values.get("href", "").strip().lower().startswith("tel:"):
            self.has_tel_link = True
        elif tag == "form":
            self.has_form = True
        elif tag == "script" and "ld+json" in values.get("type", "").lower():
            self.has_schema = True

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag == "h1" and self._in_h1:
            self._in_h1 -= 1

    def handle_data(self, data: str) -> None:
        if self._in_title and not self._skip:
            self.title_parts.append(data)
        if not self._skip:
            self.text_length += len(data.strip())


def analyze_html(source: str) -> PageFacts:
    """Parse HTML into facts; malformed markup degrades instead of raising."""
    parser = _PageParser()
    try:
        parser.feed(source or "")
        parser.close()
    except Exception:
        pass
    return PageFacts(
        title=" ".join(part.strip() for part in parser.title_parts if part.strip())[:160],
        meta_description=parser.meta_description[:300],
        h1_count=parser.h1_count,
        has_viewport=parser.has_viewport,
        has_tel_link=parser.has_tel_link,
        has_schema=parser.has_schema,
        has_form=parser.has_form,
        text_length=parser.text_length,
    )


def _check(code: str, label: str, points: int, passed: bool, detail: str) -> Check:
    return Check(code=code, label=label, points=points, passed=passed, detail=detail)


def _site_failure(lead: Lead, site: SiteCheck) -> tuple[Check, ...] | None:
    if not lead.website:
        detail = (
            "No website on the listing, so a search gives a phone number with nothing to click."
        )
        return (_check("no_site", "Own website", 40, False, detail),)
    if site.ok:
        return None
    code = "ssl_error" if site.kind == "ssl" else "http_error"
    return (
        _check(
            code,
            "Reachable over HTTPS",
            35,
            False,
            site.error or "The homepage did not load.",
        ),
    )


def _content_checks(facts: PageFacts) -> tuple[Check, ...]:
    return (
        _check(
            "no_viewport",
            "Mobile viewport",
            20,
            facts.has_viewport,
            "Viewport is pinned for phones."
            if facts.has_viewport
            else "No width=device-width viewport, so phones render a zoomed-out desktop page.",
        ),
        _check(
            "no_title",
            "Page title",
            8,
            bool(facts.title),
            f"Title: {facts.title}" if facts.title else "The page has no title element.",
        ),
        _check(
            "no_meta_description",
            "Search snippet",
            8,
            bool(facts.meta_description),
            "Meta description present."
            if facts.meta_description
            else "No meta description, so search engines invent the snippet.",
        ),
        _check(
            "no_h1",
            "Primary heading",
            8,
            facts.h1_count > 0,
            f"{facts.h1_count} h1 heading(s)." if facts.h1_count else "No h1 heading.",
        ),
        _check(
            "no_schema",
            "LocalBusiness schema",
            10,
            facts.has_schema,
            "JSON-LD present."
            if facts.has_schema
            else "No LocalBusiness JSON-LD for local search.",
        ),
    )


def _delivery_checks(facts: PageFacts, site: SiteCheck) -> tuple[Check, ...]:
    slow = site.elapsed_ms >= 1200
    heavy = site.bytes > 200_000
    thin = facts.text_length < 300
    return (
        _check(
            "no_tel_link",
            "Tap-to-call",
            14,
            facts.has_tel_link,
            "Phone number is tappable."
            if facts.has_tel_link
            else "No tel: link, so a mobile visitor has to copy the number by hand.",
        ),
        _check(
            "no_form",
            "Enquiry capture",
            6,
            facts.has_form,
            "A form captures enquiries."
            if facts.has_form
            else "No form, so out-of-hours interest is lost.",
        ),
        _check(
            "slow_page",
            "Response time",
            8,
            not slow,
            f"Responded in {site.elapsed_ms} ms."
            if not slow
            else f"Slow response: {site.elapsed_ms} ms.",
        ),
        _check(
            "heavy_page",
            "Page weight",
            6,
            not heavy,
            f"{site.bytes} bytes of HTML."
            if not heavy
            else f"Heavy HTML payload: {site.bytes} bytes.",
        ),
        _check(
            "thin_content",
            "Content depth",
            10,
            not thin,
            f"{facts.text_length} characters of copy."
            if not thin
            else f"Only {facts.text_length} characters of copy.",
        ),
    )


def build_checks(lead: Lead, site: SiteCheck) -> tuple[Check, ...]:
    """Map one fetched homepage onto the fixed check catalogue."""
    failure = _site_failure(lead, site)
    if failure is not None:
        return failure
    facts = analyze_html(site.html)
    return _content_checks(facts) + _delivery_checks(facts, site)


def audit_lead(
    lead: Lead, settings: Settings | None = None, fetcher: Fetcher | None = None
) -> AuditReport:
    """Audit one lead. Pass a Fetcher to reuse connections across a batch."""
    settings = settings or Settings()
    owned = fetcher is None
    client = fetcher or Fetcher(
        timeout_s=settings.timeout_s,
        max_bytes=settings.max_bytes,
        user_agent=settings.user_agent,
    )
    try:
        site = client.fetch(lead.website) if lead.website else SiteCheck(kind="missing")
        checks = build_checks(lead, site)
        return AuditReport(lead=lead, site=site, checks=checks, scores=compute_scores(checks))
    finally:
        if owned:
            client.close()
