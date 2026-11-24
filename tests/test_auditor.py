"""HTML fact extraction and audit report assembly."""

from __future__ import annotations

from trade_demo.auditor import CHECK_SPECS, analyze_html, audit_lead, build_checks
from trade_demo.fetcher import Fetcher
from trade_demo.models import Lead, SiteCheck

GOOD = (
    """
<html><head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Northgate Plumbing</title>
<meta name="description" content="Plumbing across Leeds.">
<script type="application/ld+json">{"@type":"LocalBusiness"}</script>
</head><body>
<h1>Northgate Plumbing</h1>
<a href="tel:+441134960000">Call</a>
<form><input name="phone"></form>
<p>"""
    + ("Real copy about drains and boilers. " * 20)
    + """</p>
</body></html>
"""
)


class StubFetcher:
    def __init__(self, site: SiteCheck) -> None:
        self.site = site
        self.calls = 0

    def fetch(self, url: str) -> SiteCheck:
        self.calls += 1
        return self.site


def test_viewport_is_detected() -> None:
    assert analyze_html(GOOD).has_viewport is True


def test_fixed_width_viewport_is_not_responsive() -> None:
    page = '<meta name="viewport" content="width=1024"><h1>x</h1>'
    assert analyze_html(page).has_viewport is False


def test_title_and_description_are_extracted() -> None:
    facts = analyze_html(GOOD)
    assert facts.title == "Northgate Plumbing"
    assert facts.meta_description == "Plumbing across Leeds."


def test_multiple_h1_headings_are_counted() -> None:
    assert analyze_html("<h1>One</h1><h1>Two</h1>").h1_count == 2


def test_tel_link_is_detected() -> None:
    assert analyze_html('<a href="TEL:+44113">Call</a>').has_tel_link is True
    assert analyze_html('<a href="#contact">Call</a>').has_tel_link is False


def test_schema_and_form_are_detected() -> None:
    facts = analyze_html(GOOD)
    assert facts.has_schema is True
    assert facts.has_form is True


def test_script_text_does_not_inflate_copy_length() -> None:
    without_script = analyze_html("<p>abc</p>")
    with_script = analyze_html("<script>var x = 'a long string here';</script><p>abc</p>")
    assert with_script.text_length == without_script.text_length


def test_malformed_html_degrades_to_empty_facts() -> None:
    facts = analyze_html("<div><span></div")
    assert facts.h1_count == 0
    assert facts.text_length >= 0


def test_no_website_produces_a_single_finding() -> None:
    report = audit_lead(Lead(name="No Site", trade="roofer"))
    assert [check.code for check in report.checks] == ["no_site"]
    assert report.scores.opportunity == 40
    assert report.site.html == ""


def test_fetch_is_skipped_when_there_is_no_website() -> None:
    stub = StubFetcher(SiteCheck(ok=True))
    audit_lead(Lead(name="No Site"), fetcher=stub)  # type: ignore[arg-type]
    assert stub.calls == 0


def test_ssl_failure_becomes_a_single_high_finding() -> None:
    stub = StubFetcher(SiteCheck(kind="ssl", error="certificate rejected"))
    report = audit_lead(Lead(name="Bad Cert", website="https://bad.example"), fetcher=stub)  # type: ignore[arg-type]
    assert [check.code for check in report.checks] == ["ssl_error"]
    assert report.findings[0].severity == "high"
    assert report.scores.mobile == 0


def test_network_failure_maps_to_http_error() -> None:
    stub = StubFetcher(SiteCheck(kind="network", error="timed out"))
    report = audit_lead(Lead(name="Down", website="https://down.example"), fetcher=stub)  # type: ignore[arg-type]
    assert report.checks[0].code == "http_error"
    assert "timed out" in report.checks[0].detail


def test_healthy_page_passes_every_check(origin: tuple[str, object]) -> None:
    base, _server = origin
    lead = Lead(name="Northgate", website=f"{base}/good")
    with Fetcher(timeout_s=2) as client:
        report = audit_lead(lead, fetcher=client)
    assert report.site.ok is True
    assert report.findings == ()
    assert report.scores.opportunity == 0


def test_legacy_page_reports_mobile_and_conversion_gaps(origin: tuple[str, object]) -> None:
    base, _server = origin
    lead = Lead(name="Old Trade", website=f"{base}/old")
    with Fetcher(timeout_s=2) as client:
        report = audit_lead(lead, fetcher=client)
    codes = {check.code for check in report.findings}
    assert {"no_viewport", "no_tel_link", "no_schema", "no_form"} <= codes
    assert report.scores.mobile < 100
    assert report.scores.priority in {"hot", "warm"}


def test_http_error_response_is_reported(origin: tuple[str, object]) -> None:
    base, _server = origin
    lead = Lead(name="Blocked", website=f"{base}/forbidden")
    with Fetcher(timeout_s=2) as client:
        report = audit_lead(lead, fetcher=client)
    assert report.checks[0].code == "http_error"
    assert report.site.status == 403


def test_checks_detail_mentions_page_weight() -> None:
    site = SiteCheck(ok=True, bytes=12, elapsed_ms=10, html=GOOD)
    checks = build_checks(Lead(name="Heavy", website="https://x.example"), site)
    heavy = next(check for check in checks if check.code == "heavy_page")
    assert heavy.passed is True
    assert "12 bytes" in heavy.detail


def test_check_catalogue_codes_are_unique_and_weighted() -> None:
    codes = [spec.code for spec in CHECK_SPECS]
    assert len(codes) == len(set(codes))
    assert all(spec.points > 0 for spec in CHECK_SPECS)
    assert {spec.code for spec in CHECK_SPECS} == {
        "no_viewport",
        "no_title",
        "no_meta_description",
        "no_h1",
        "no_schema",
        "no_tel_link",
        "no_form",
        "slow_page",
        "heavy_page",
        "thin_content",
    }
