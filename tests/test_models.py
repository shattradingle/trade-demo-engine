"""Domain model, slug and telephone normalisation tests."""

from __future__ import annotations

import json

import pytest

from trade_demo.models import (
    AuditReport,
    BuildResult,
    Check,
    Lead,
    Scores,
    SiteCheck,
    slugify,
    tel_href,
    unique_slug,
)


def test_lead_trims_whitespace() -> None:
    lead = Lead(name="  Northgate Plumbing  ", area=" Leeds ")
    assert lead.name == "Northgate Plumbing"
    assert lead.area == "Leeds"


def test_lead_requires_a_name() -> None:
    with pytest.raises(ValueError, match="name"):
        Lead(name="   ")


def test_lead_from_mapping_defaults_trade() -> None:
    lead = Lead.from_mapping({"name": "A1 Electrical"})
    assert lead.trade == "plumber"
    assert lead.phone == ""


def test_lead_from_mapping_ignores_unknown_keys() -> None:
    lead = Lead.from_mapping({"name": "A1 Electrical", "internal_note": "drop me"})
    assert lead.as_dict() == {
        "name": "A1 Electrical",
        "trade": "plumber",
        "area": "",
        "phone": "",
        "email": "",
        "website": "",
        "address": "",
        "postcode": "",
    }


def test_lead_from_mapping_rejects_non_mapping() -> None:
    with pytest.raises(TypeError):
        Lead.from_mapping(["not", "a", "mapping"])  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("name", "postcode", "expected"),
    [
        ("Northgate Plumbing", "LS1 4AB", "northgate-plumbing-ls1-4ab"),
        ("A & B Roofing", "", "a-b-roofing"),
        ("Café Electrics", "", "cafe-electrics"),
        ("---", "", "business"),
        ("  ", "  ", "business"),
    ],
)
def test_slugify(name: str, postcode: str, expected: str) -> None:
    assert slugify(name, postcode) == expected


def test_slugify_truncates_on_a_boundary() -> None:
    slug = slugify("A very long business name that keeps going", max_length=12)
    assert slug == "a-very-long"
    assert len(slug) <= 12


def test_unique_slug_uses_first_free_suffix() -> None:
    assert unique_slug("acme", set()) == "acme"
    assert unique_slug("acme", {"acme"}) == "acme-2"
    assert unique_slug("acme", {"acme", "acme-2", "acme-3"}) == "acme-4"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("0113 496 0000", "tel:+441134960000"),
        ("+44 113 496 0000", "tel:+441134960000"),
        ("0044 113 496 0000", "tel:+441134960000"),
        ("447700900123", "tel:+447700900123"),
        ("+353 1 555 0100", "tel:+35315550100"),
        ("", ""),
        ("no digits", ""),
    ],
)
def test_tel_href(raw: str, expected: str) -> None:
    assert tel_href(raw) == expected


@pytest.mark.parametrize(
    ("points", "passed", "severity"),
    [(40, False, "high"), (14, False, "medium"), (6, False, "low"), (40, True, "none")],
)
def test_check_severity(points: int, passed: bool, severity: str) -> None:
    check = Check("code", "label", points, passed, "detail")
    assert check.severity == severity


@pytest.mark.parametrize(
    ("opportunity", "priority"),
    [(80, "hot"), (60, "hot"), (59, "warm"), (35, "warm"), (34, "cold"), (0, "cold")],
)
def test_score_priority(opportunity: int, priority: str) -> None:
    assert Scores(opportunity, 0, 0, 0).priority == priority


def test_report_payload_is_stable_and_drops_html() -> None:
    lead = Lead(name="Northgate", website="https://northgate.example")
    checks = (
        Check("no_viewport", "Mobile", 20, False, "No viewport."),
        Check("no_title", "Title", 8, True, "Title present."),
    )
    report = AuditReport(
        lead=lead,
        site=SiteCheck(url=lead.website, ok=True, kind="ok", html="<html>secret</html>"),
        checks=checks,
        scores=Scores(20, 55, 70, 88),
    )
    payload = report.as_dict()
    text = json.dumps(payload, sort_keys=True)
    assert "secret" not in text
    assert [check["code"] for check in payload["checks"]] == ["no_viewport", "no_title"]
    assert payload["scores"] == {
        "opportunity": 20,
        "mobile": 55,
        "conversion": 70,
        "seo": 88,
        "priority": "cold",
    }


def test_findings_are_ordered_by_weight() -> None:
    report = AuditReport(
        lead=Lead(name="Northgate"),
        site=SiteCheck(),
        checks=(
            Check("small", "Small", 5, False, "small"),
            Check("big", "Big", 30, False, "big"),
            Check("passed", "Passed", 50, True, "passed"),
        ),
        scores=Scores(35, 0, 0, 0),
    )
    assert [check.code for check in report.findings] == ["big", "small"]


def test_build_result_serialises_paths() -> None:
    result = BuildResult(
        "Northgate",
        "northgate",
        "/tmp/x",
        "/tmp/x/index.html",
        "/tmp/x/audit.json",
        Scores(40, 20, 30, 10),
    )
    payload = result.as_dict()
    assert payload["slug"] == "northgate"
    assert payload["scores"]["opportunity"] == 40
