"""Scoring weights, caps and offline handling."""

from __future__ import annotations

from collections.abc import Iterable

from trade_demo.models import Check
from trade_demo.scoring import compute_scores, opportunity_score

WEIGHTS = {
    "no_viewport": 20,
    "no_title": 8,
    "no_meta_description": 8,
    "no_h1": 8,
    "no_tel_link": 14,
    "no_schema": 10,
    "no_form": 6,
    "slow_page": 8,
    "heavy_page": 6,
    "thin_content": 10,
    "no_site": 40,
    "ssl_error": 35,
    "http_error": 35,
}


def checks_from(codes: Iterable[str]) -> tuple[Check, ...]:
    failed = set(codes)
    return tuple(
        Check(code, code, weight, code not in failed, code) for code, weight in WEIGHTS.items()
    )


def test_healthy_site_scores_full_quality() -> None:
    scores = compute_scores(checks_from(()))
    assert scores.opportunity == 0
    assert (scores.mobile, scores.conversion, scores.seo) == (100, 100, 100)
    assert scores.priority == "cold"


def test_missing_viewport_hits_mobile_hardest() -> None:
    scores = compute_scores(checks_from({"no_viewport"}))
    assert scores.opportunity == 20
    assert scores.mobile == 55
    assert scores.conversion == 100


def test_missing_tel_link_hits_conversion() -> None:
    scores = compute_scores(checks_from({"no_tel_link"}))
    assert scores.conversion == 70
    assert scores.mobile == 100


def test_missing_title_and_description_hit_search() -> None:
    scores = compute_scores(checks_from({"no_title", "no_meta_description"}))
    assert scores.seo == 55
    assert scores.opportunity == 16


def test_slow_page_affects_two_dimensions() -> None:
    scores = compute_scores(checks_from({"slow_page"}))
    assert scores.mobile == 90
    assert scores.conversion == 95


def test_opportunity_is_capped_at_one_hundred() -> None:
    assert opportunity_score(checks_from(WEIGHTS.keys())) == 100


def test_no_site_clears_quality_but_keeps_opportunity() -> None:
    scores = compute_scores(checks_from({"no_site"}))
    assert scores.opportunity == 40
    assert scores.mobile == scores.conversion == scores.seo == 0


def test_ssl_failure_clears_quality() -> None:
    scores = compute_scores(checks_from({"ssl_error"}))
    assert scores.opportunity == 35
    assert scores.mobile == 0
    assert scores.priority == "warm"


def test_passed_checks_never_add_points() -> None:
    checks = tuple(Check(code, code, weight, True, code) for code, weight in WEIGHTS.items())
    assert opportunity_score(checks) == 0


def test_multi_gap_page_is_hot() -> None:
    scores = compute_scores(checks_from({"no_viewport", "no_tel_link", "no_form", "thin_content"}))
    assert scores.opportunity == 50
    assert scores.priority == "warm"
    assert scores.mobile == 40


def test_offline_network_error_has_no_dimension_score() -> None:
    scores = compute_scores(checks_from({"http_error"}))
    assert (scores.mobile, scores.conversion, scores.seo) == (0, 0, 0)
    assert scores.priority == "warm"
