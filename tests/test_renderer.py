"""Renderer output, escaping and structural validation."""

from __future__ import annotations

import json
import re

import pytest

from trade_demo.config import Settings
from trade_demo.models import Lead
from trade_demo.renderer import render_page, validate_page
from trade_demo.templates import CSS, profile_for


def schema_payload(source: str) -> dict[str, object]:
    match = re.search(r'<script type="application/ld\+json">(.*?)</script>', source, re.S)
    assert match is not None
    return json.loads(match.group(1))


def test_render_is_a_complete_document(lead: Lead) -> None:
    source = render_page(lead)
    assert source.startswith("<!doctype html>")
    assert '<meta name="viewport" content="width=device-width, initial-scale=1">' in source
    assert source.rstrip().endswith("</html>")


def test_render_contains_business_and_trade(lead: Lead) -> None:
    source = render_page(lead)
    assert "Northgate Plumbing" in source
    assert "Plumber &amp; Heating Engineer" in source
    assert "Leeds LS1" in source


def test_phone_number_is_tappable(lead: Lead) -> None:
    source = render_page(lead)
    assert 'href="tel:+441134960000"' in source


def test_schema_contains_local_business_data(lead: Lead) -> None:
    payload = schema_payload(render_page(lead))
    assert payload["@type"] == "LocalBusiness"
    assert payload["name"] == lead.name
    assert payload["telephone"] == "+441134960000"
    assert payload["address"]["postalCode"] == "LS1 4AB"


def test_page_is_noindexed(lead: Lead) -> None:
    source = render_page(lead)
    assert '<meta name="robots" content="noindex, nofollow">' in source
    assert "Preview concept built for" in source


@pytest.mark.parametrize("trade", ["plumber", "electrician", "roofer", "locksmith", "hvac"])
def test_every_vertical_renders_and_validates(trade: str) -> None:
    lead = Lead(name="Test Trade Ltd", trade=trade, area="Leeds", phone="0113 496 0000")
    source = render_page(lead)
    assert profile_for(trade).tagline in source
    assert validate_page(source, lead) == []


def test_render_is_byte_deterministic(lead: Lead) -> None:
    assert render_page(lead) == render_page(lead)


def test_css_theme_slots_are_replaced(lead: Lead) -> None:
    source = render_page(Lead(name="Sparks", trade="electrician"))
    assert "__ACCENT__" not in source
    assert "#f5c542" in source
    themed = CSS.replace("__ACCENT__", "#f5c542").replace("__ACCENT_DARK__", "#7a5b00")
    assert themed in source


def test_html_is_escaped() -> None:
    lead = Lead(name='<script>alert("x")</script>', trade="plumber")
    source = render_page(lead)
    assert '<script>alert("x")</script>' not in source
    assert "&lt;script&gt;" in source


def test_schema_cannot_break_out_of_its_script_tag() -> None:
    lead = Lead(name="</script><b>owned</b>")
    source = render_page(lead)
    assert source.count("</script>") == 1
    payload = schema_payload(source)
    assert payload["name"] == "</script><b>owned</b>"


def test_email_only_business_gets_a_mail_link() -> None:
    lead = Lead(name="Mail Only", email="quote@example.com")
    source = render_page(lead)
    assert 'href="mailto:quote@example.com"' in source
    assert validate_page(source, lead) == []


def test_business_without_contact_details_still_gets_a_quote_anchor() -> None:
    lead = Lead(name="Bare Minimum")
    source = render_page(lead)
    assert 'href="#contact"' in source
    assert validate_page(source, lead) == []


def test_custom_brand_appears_in_the_footer(lead: Lead) -> None:
    source = render_page(lead, Settings(brand_name="Demo Works"))
    assert "Built by Demo Works" in source


def test_address_is_rendered_when_present(lead: Lead) -> None:
    source = render_page(lead)
    assert "4 Northgate" in source
    assert "LS1 4AB" in source


def test_validation_accepts_a_good_page(lead: Lead) -> None:
    assert validate_page(render_page(lead), lead) == []


def test_validation_rejects_a_missing_viewport(lead: Lead) -> None:
    source = render_page(lead)
    broken = re.sub(r'<meta name="viewport"[^>]*>', "", source)
    assert "missing responsive viewport" in validate_page(broken, lead)


def test_validation_rejects_a_missing_business_name(lead: Lead) -> None:
    source = render_page(lead).replace("Northgate Plumbing", "Another Firm")
    assert "business name not present" in validate_page(source, lead)


def test_validation_rejects_unrendered_tokens(lead: Lead) -> None:
    source = render_page(lead).replace("</body>", "{{ slot }}</body>")
    assert "unrendered template token" in validate_page(source, lead)


def test_validation_rejects_unbalanced_tags(lead: Lead) -> None:
    source = render_page(lead).replace("</main>", "</main><div>")
    problems = validate_page(source, lead)
    assert any(problem.startswith("tag balance") for problem in problems)


def test_validation_rejects_external_scripts(lead: Lead) -> None:
    source = render_page(lead).replace(
        "</body>", '<script src="https://cdn.example/x.js"></script></body>'
    )
    assert "external script found" in validate_page(source, lead)


def test_email_header_injection_is_never_linked() -> None:
    lead = Lead(name="Mail", email="quote@example.com\r\nBcc: other@example.com")
    source = render_page(lead)
    assert "Bcc" not in source
    assert "mailto:" not in source
    assert validate_page(source, lead) == []
