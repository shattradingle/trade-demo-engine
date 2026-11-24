"""Vertical profiles and copy generation."""

from __future__ import annotations

import pytest

from trade_demo.models import Lead
from trade_demo.templates import CSS, VERTICALS, copy_for, profile_for, themed_css

VERTICAL_KEYS = ("plumber", "electrician", "roofer", "locksmith", "hvac")


@pytest.mark.parametrize("key", VERTICAL_KEYS)
def test_each_vertical_has_complete_copy(key: str) -> None:
    profile = profile_for(key)
    assert profile.key == key
    assert profile.title
    assert len(profile.services) == 4
    assert len(profile.proof) == 3
    assert len(profile.faq) == 3
    assert profile.accent.startswith("#")


@pytest.mark.parametrize("key", VERTICAL_KEYS)
def test_profiles_do_not_claim_credentials_or_numbers(key: str) -> None:
    profile = VERTICALS[key]
    corpus = " ".join((profile.tagline, *profile.services, *profile.proof))
    assert not any(character.isdigit() for character in corpus)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("plumbing", "plumber"),
        ("Plumber", "plumber"),
        ("ELECTRICAL", "electrician"),
        ("roofing", "roofer"),
        ("Locks", "locksmith"),
        ("air conditioning", "hvac"),
    ],
)
def test_trade_aliases(raw: str, expected: str) -> None:
    assert profile_for(raw).key == expected


def test_unknown_trade_gets_a_generated_profile() -> None:
    profile = profile_for("blacksmith")
    assert profile.key == "general"
    assert profile.title == "Blacksmith"
    assert "blacksmith" in profile.service


def test_empty_trade_falls_back_to_local_trade() -> None:
    profile = profile_for("")
    assert profile.title == "Local Trade"
    assert profile.tagline == "Local trade work, quoted clearly before it starts."
    assert len(profile.services) == 4


def test_copy_uses_the_business_name_and_area() -> None:
    copy = copy_for(Lead(name="Northgate", trade="plumber", area="Leeds LS1"))
    assert "Northgate" in copy.intro
    assert "Leeds LS1" in copy.intro
    assert "plumbing" in copy.intro


def test_copy_without_area_reads_naturally() -> None:
    copy = copy_for(Lead(name="Northgate", trade="roofer"))
    assert "the local area" in copy.intro


def test_copy_is_deterministic() -> None:
    lead = Lead(name="Northgate", trade="hvac", area="Leeds")
    assert copy_for(lead) == copy_for(lead)


def test_css_has_theme_slots() -> None:
    assert "__ACCENT__" in CSS
    assert "__ACCENT_DARK__" in CSS
    assert "@media" in CSS


def test_themed_css_is_cached_per_palette() -> None:
    first = themed_css(profile_for("plumber"))
    second = themed_css(profile_for("plumbing"))
    assert first is second
    assert first != themed_css(profile_for("electrician"))
    assert "__ACCENT__" not in first
