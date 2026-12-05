"""Read-only homepage inspection: fetch, parse and turn gaps into findings."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from html.parser import HTMLParser

from .config import Settings
from .fetcher import Fetcher, HttpClient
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
        values: dict[str, str] = {}
        for key, value in attrs:
            values[key.lower()] = value or ""
        if tag in {"script", "style"}:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        elif tag == "h1":
            self._in_h1 += 1
            self.h1_count += 1
        elif tag == "meta":
            self._handle_meta(values)
        elif tag == "a" and values.get("href", "").strip().lower().startswith("tel:"):
            self.has_tel_link = True
        elif tag == "form":
            self.has_form = True
        elif tag == "script" and "ld+json" in values.get("type", "").lower():
            self.has_schema = True

    def _handle_meta(self, values: dict[str, str]) -> None:
        name = values.get("name", "").lower()
        content = values.get("content", "")
        if name == "viewport" and "width=device-width" in content.replace(" ", "").lower():
            self.has_viewport = True
        elif name == "description" and content.strip():
            self.meta_description = content.strip()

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
    except Exception as exc:
        logging.getLogger(__name__).debug("malformed HTML while parsing page: %s", exc)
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


@dataclass(frozen=True, slots=True)
class CheckSpec:
    """One row of the fixed catalogue: weight, predicate and both verdict texts."""

    code: str
    label: str
    points: int
    failed: Callable[[PageFacts, SiteCheck], bool]
    passed_detail: str
    failed_detail: str


CHECK_SPECS: tuple[CheckSpec, ...] = (
    CheckSpec(
        "no_viewport",
        "Mobile viewport",
        20,
        lambda facts, _site: not facts.has_viewport,
        "Viewport is pinned for phones.",
        "No width=device-width viewport, so phones render a zoomed-out desktop page.",
    ),
    CheckSpec(
        "no_title",
        "Page title",
        8,
        lambda facts, _site: not facts.title,
        "Title: {title}",
        "The page has no title element.",
    ),
    CheckSpec(
        "no_meta_description",
        "Search snippet",
        8,
        lambda facts, _site: not facts.meta_description,
        "Meta description present.",
        "No meta description, so search engines invent the snippet.",
    ),
    CheckSpec(
        "no_h1",
        "Primary heading",
        8,
        lambda facts, _site: facts.h1_count == 0,
        "{h1_count} h1 heading(s).",
        "No h1 heading.",
    ),
    CheckSpec(
        "no_schema",
        "LocalBusiness schema",
        10,
        lambda facts, _site: not facts.has_schema,
        "JSON-LD present.",
        "No LocalBusiness JSON-LD for local search.",
    ),
    CheckSpec(
        "no_tel_link",
        "Tap-to-call",
        14,
        lambda facts, _site: not facts.has_tel_link,
        "Phone number is tappable.",
        "No tel: link, so a mobile visitor has to copy the number by hand.",
    ),
    CheckSpec(
        "no_form",
        "Enquiry capture",
        6,
        lambda facts, _site: not facts.has_form,
        "A form captures enquiries.",
        "No form, so out-of-hours interest is lost.",
    ),
    CheckSpec(
        "slow_page",
        "Response time",
        8,
        lambda _facts, site: site.elapsed_ms >= 1200,
        "Responded in {elapsed_ms} ms.",
        "Slow response: {elapsed_ms} ms.",
    ),
    CheckSpec(
        "heavy_page",
        "Page weight",
        6,
        lambda _facts, site: site.bytes > 200_000,
        "{bytes} bytes of HTML.",
        "Heavy HTML payload: {bytes} bytes.",
    ),
    CheckSpec(
        "thin_content",
        "Content depth",
        10,
        lambda facts, _site: facts.text_length < 300,
        "{text_length} characters of copy.",
        "Only {text_length} characters of copy.",
    ),
)


def _site_failure(lead: Lead, site: SiteCheck) -> tuple[Check, ...] | None:
    if not lead.website:
        detail = (
            "No website on the listing, so a search gives a phone number with nothing to click."
        )
        return (Check(code="no_site", label="Own website", points=40, passed=False, detail=detail),)
    if site.ok:
        return None
    code = "ssl_error" if site.kind == "ssl" else "http_error"
    return (
        Check(
            code=code,
            label="Reachable over HTTPS",
            points=35,
            passed=False,
            detail=site.error or "The homepage did not load.",
        ),
    )


def _fact_values(facts: PageFacts, site: SiteCheck) -> dict[str, object]:
    return {
        "title": facts.title,
        "meta_description": facts.meta_description,
        "h1_count": facts.h1_count,
        "elapsed_ms": site.elapsed_ms,
        "bytes": site.bytes,
        "text_length": facts.text_length,
    }


def _build_check(
    spec: CheckSpec, facts: PageFacts, site: SiteCheck, values: dict[str, object]
) -> Check:
    passed = not spec.failed(facts, site)
    template = spec.passed_detail if passed else spec.failed_detail
    return Check(
        code=spec.code,
        label=spec.label,
        points=spec.points,
        passed=passed,
        detail=template.format_map(values),
    )


def build_checks(lead: Lead, site: SiteCheck) -> tuple[Check, ...]:
    """Map one fetched homepage onto the fixed check catalogue."""
    failure = _site_failure(lead, site)
    if failure is not None:
        return failure
    facts = analyze_html(site.html)
    values = _fact_values(facts, site)
    return tuple(_build_check(spec, facts, site, values) for spec in CHECK_SPECS)


def audit_lead(
    lead: Lead, settings: Settings | None = None, fetcher: HttpClient | None = None
) -> AuditReport:
    """Audit one lead. Pass a fetcher to reuse connections across a batch."""
    settings = settings or Settings()
    owned = fetcher is None
    client = fetcher or Fetcher.from_settings(settings)
    try:
        site = client.fetch(lead.website) if lead.website else SiteCheck(kind="missing")
        checks = build_checks(lead, site)
        return AuditReport(lead=lead, site=site, checks=checks, scores=compute_scores(checks))
    finally:
        if owned:
            client.close()
