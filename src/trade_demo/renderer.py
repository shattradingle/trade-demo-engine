"""Deterministic HTML rendering and structural validation of preview pages."""

from __future__ import annotations

import json
import re
from html.parser import HTMLParser

from .config import Settings
from .layout import (
    Contact,
    address_block,
    esc,
    faq_items,
    page_footer,
    page_head,
    page_header,
    page_main,
    proof_items,
    service_cards,
)
from .models import Lead, tel_href
from .templates import copy_for, profile_for, themed_css

VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)


class _TagBalance(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_TAGS:
            return
        if not self.stack:
            self.errors.append(f"stray </{tag}>")
        elif self.stack[-1] == tag:
            self.stack.pop()
        elif tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.errors.append(f"unclosed <{self.stack.pop()}> before </{tag}>")
            self.stack.pop()
        else:
            self.errors.append(f"stray </{tag}>")

    def close(self) -> None:
        super().close()
        for tag in reversed(self.stack):
            self.errors.append(f"unclosed <{tag}>")


def _schema(lead: Lead, contact: Contact, tagline: str) -> str:
    payload: dict[str, object] = {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "name": lead.name,
        "description": tagline,
        "areaServed": lead.area,
    }
    if contact.dial:
        payload["telephone"] = contact.dial.removeprefix("tel:")
    if contact.website:
        payload["url"] = contact.website
    address: dict[str, str] = {"@type": "PostalAddress", "addressCountry": "GB"}
    if lead.address:
        address["streetAddress"] = lead.address
    if lead.postcode:
        address["postalCode"] = lead.postcode
    if len(address) > 2:
        payload["address"] = address
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text.replace("<", "\\u003c").replace(">", "\\u003e")


def render_page(lead: Lead, settings: Settings | None = None) -> str:
    """Render one preview page. The same lead and settings always give the same bytes."""
    settings = settings or Settings()
    profile = profile_for(lead.trade)
    copy = copy_for(lead, profile)
    contact = Contact.from_lead(lead)
    primary, secondary = contact.primary, contact.secondary
    area_label = lead.area or "your area"
    title = f"{lead.name} | {profile.title} in {area_label}"
    head = page_head(
        profile,
        title,
        lead.name,
        area_label,
        themed_css(profile),
        _schema(lead, contact, copy.tagline),
    )
    header = page_header(
        lead,
        profile,
        copy,
        area_label,
        contact,
        primary,
        secondary,
        proof_items(copy.proof),
    )
    main = page_main(
        service_cards(copy.services),
        faq_items(copy.faq),
        contact,
        address_block(lead),
        primary,
        secondary,
    )
    return "\n".join(
        (
            head,
            header,
            main,
            page_footer(settings.brand_name, lead.name),
            f'<div class="callbar">{primary}{secondary}</div>',
            "</body>",
            "</html>",
            "",
        )
    )


def validate_page(source: str, lead: Lead) -> list[str]:
    """Return a list of structural problems. An empty list means shippable."""
    problems: list[str] = []
    lowered = source.lower()
    if not lowered.startswith("<!doctype html>"):
        problems.append("missing doctype")
    if '<html lang="en-gb">' not in lowered:
        problems.append("missing en-GB lang")
    if not re.search(r'(?is)<meta\b[^>]*name="viewport"[^>]*width=device-width', source):
        problems.append("missing responsive viewport")
    if "<title>" not in lowered:
        problems.append("missing title")
    if 'name="robots" content="noindex, nofollow"' not in lowered:
        problems.append("missing noindex robots directive")
    if esc(lead.name) not in source:
        problems.append("business name not present")
    if "<script src=" in lowered:
        problems.append("external script found")
    if "{{" in source:
        problems.append("unrendered template token")
    if tel_href(lead.phone) and esc(tel_href(lead.phone)) not in source:
        problems.append("phone number is not tappable")
    if "</body>" not in lowered or "</html>" not in lowered:
        problems.append("document is not closed")
    parser = _TagBalance()
    try:
        parser.feed(source)
        parser.close()
    except Exception:
        problems.append("unparseable HTML")
        return problems
    problems.extend(f"tag balance: {error}" for error in parser.errors[:3])
    return problems
