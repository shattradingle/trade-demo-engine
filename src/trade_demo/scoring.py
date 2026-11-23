"""Deterministic scoring: opportunity for the seller, quality for the buyer."""

from __future__ import annotations

from .models import Check, Scores

MOBILE_WEIGHTS = {"no_viewport": 45, "heavy_page": 20, "thin_content": 15, "slow_page": 10}
CONVERSION_WEIGHTS = {
    "no_tel_link": 30,
    "no_form": 20,
    "no_schema": 10,
    "no_meta_description": 5,
    "slow_page": 5,
}
SEO_WEIGHTS = {
    "no_title": 25,
    "no_meta_description": 20,
    "no_h1": 20,
    "no_schema": 15,
    "no_viewport": 10,
}
OFFLINE_CODES = frozenset({"no_site", "ssl_error", "http_error"})


def _clamp(value: int) -> int:
    return max(0, min(100, value))


def opportunity_score(checks: tuple[Check, ...]) -> int:
    """Sum the weight of every failed check, capped at 100."""
    return _clamp(sum(check.points for check in checks if not check.passed))


def _dimension(checks: tuple[Check, ...], weights: dict[str, int]) -> int:
    failed = {check.code for check in checks if not check.passed}
    penalty = sum(points for code, points in weights.items() if code in failed)
    return _clamp(100 - penalty)


def compute_scores(checks: tuple[Check, ...]) -> Scores:
    """Return all four numbers; an offline site scores nothing on quality."""
    opportunity = opportunity_score(checks)
    offline = any(not check.passed and check.code in OFFLINE_CODES for check in checks)
    if offline:
        return Scores(opportunity=opportunity, mobile=0, conversion=0, seo=0)
    return Scores(
        opportunity=opportunity,
        mobile=_dimension(checks, MOBILE_WEIGHTS),
        conversion=_dimension(checks, CONVERSION_WEIGHTS),
        seo=_dimension(checks, SEO_WEIGHTS),
    )
