"""Deterministic HTML rendering and structural validation of preview pages."""

from __future__ import annotations

import html
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit

from .config import Settings
from .models import Lead, tel_href
from .templates import CSS, Copy, Vertical, copy_for, profile_for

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


def _e(value: str) -> str:
    return html.escape(value, quote=True)


def _safe_url(value: str) -> str:
    text = (value or "").strip()
    parsed = urlsplit(text)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        return ""
    if parsed.username or parsed.password:
        return ""
    return text


def _cta(lead: Lead, dial: str, website: str) -> tuple[str, str]:
    primary = '<a class="btn primary" href="#contact">Request a quote</a>'
    if dial:
        primary = f'<a class="btn primary" href="{_e(dial)}">Call {_e(lead.phone)}</a>'
    elif lead.email:
        primary = f'<a class="btn primary" href="mailto:{_e(lead.email)}">Email for a quote</a>'

    secondary = '<a class="btn ghost" href="#services">See services</a>'
    if dial and lead.email:
        secondary = f'<a class="btn ghost" href="mailto:{_e(lead.email)}">Email instead</a>'
    elif website:
        secondary = f'<a class="btn ghost" href="{_e(website)}" rel="noopener">Current site</a>'
    elif lead.email:
        secondary = f'<a class="btn ghost" href="mailto:{_e(lead.email)}">Email</a>'
    return primary, secondary


def _schema(lead: Lead, dial: str, website: str) -> str:
    payload: dict[str, object] = {
        "@context": "https://schema.org",
        "@type": "LocalBusiness",
        "name": lead.name,
        "description": copy_for(lead).tagline,
        "areaServed": lead.area,
    }
    if dial:
        payload["telephone"] = dial.removeprefix("tel:")
    if website:
        payload["url"] = website
    address: dict[str, str] = {"@type": "PostalAddress", "addressCountry": "GB"}
    if lead.address:
        address["streetAddress"] = lead.address
    if lead.postcode:
        address["postalCode"] = lead.postcode
    if len(address) > 2:
        payload["address"] = address
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text.replace("<", "\\u003c").replace(">", "\\u003e")


def _contact_body(lead: Lead, dial: str) -> str:
    if dial:
        return f'<p>Call <a href="{_e(dial)}">{_e(lead.phone)}</a> for a quote or a call-out.</p>'
    if lead.email:
        return f'<p>Email <a href="mailto:{_e(lead.email)}">{_e(lead.email)}</a> for a quote.</p>'
    return "<p>Reply to the outreach message with the job and a good time to talk.</p>"


def _header_contact(lead: Lead, dial: str) -> str:
    if dial:
        return f'<a href="{_e(dial)}">{_e(lead.phone)}</a>'
    if lead.email:
        return f'<a href="mailto:{_e(lead.email)}">{_e(lead.email)}</a>'
    return "Local enquiries"


def _page_head(
    profile: Vertical, title: str, business: str, area_label: str, css: str, schema: str
) -> str:
    accent = profile.accent
    service = profile.service
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="theme-color" content="{accent}">
<meta name="robots" content="noindex, nofollow">
<title>{title}</title>
<meta
  name="description"
  content="{business} provides {_e(service)} around {area_label}."
>
<link rel="icon" href="data:,">
<style>
{css}
</style>
<script type="application/ld+json">{schema}</script>
</head>"""


def _page_header(
    lead: Lead,
    profile: Vertical,
    copy: Copy,
    area_label: str,
    header_contact: str,
    primary: str,
    secondary: str,
    proof: str,
) -> str:
    return f"""<body>
<div class="ribbon">Preview concept built for <strong>{_e(lead.name)}</strong>.
  Not a live site.</div>
<header>
  <div class="wrap">
    <div class="brand">
      <span class="brand-name">{_e(lead.name)}</span>
      <span class="header-call">{header_contact}</span>
    </div>
    <p class="eyebrow">{_e(profile.title)} &middot; {area_label}</p>
    <h1>{_e(lead.name)}</h1>
    <p class="lede">{_e(copy.tagline)}</p>
    <div class="cta-row">
      {primary}
      {secondary}
    </div>
    <p class="note">{_e(copy.intro)}</p>
    <ul class="proof">
{proof}
    </ul>
  </div>
</header>"""


def _page_main(
    cards: str,
    faq: str,
    contact_body: str,
    address: str,
    primary: str,
    secondary: str,
) -> str:
    return f"""<main>
  <section id="services">
    <div class="wrap">
      <h2>What we do</h2>
      <div class="grid">
{cards}
      </div>
    </div>
  </section>
  <section id="how">
    <div class="wrap">
      <h2>How it works</h2>
      <div class="steps">
        <div class="step"><b>1</b><p>Call or message with the job and where you are.</p></div>
        <div class="step"><b>2</b><p>Get a clear price and a time that works.</p></div>
        <div class="step"><b>3</b><p>The work is done and the area is left clean.</p></div>
      </div>
    </div>
  </section>
  <section id="faq">
    <div class="wrap">
      <h2>Common questions</h2>
      <div class="faq">
{faq}
      </div>
    </div>
  </section>
  <section id="contact">
    <div class="wrap">
      <div class="contact">
        <h2>Get a quote</h2>
        {contact_body}
        {address}
        <div class="cta-row">{primary}{secondary}</div>
      </div>
    </div>
  </section>
</main>"""


def render_page(lead: Lead, settings: Settings | None = None) -> str:
    """Render one preview page. The same lead and settings always give the same bytes."""
    settings = settings or Settings()
    profile = profile_for(lead.trade)
    copy = copy_for(lead)
    dial = tel_href(lead.phone)
    website = _safe_url(lead.website)
    primary, secondary = _cta(lead, dial, website)
    css = CSS.replace("__ACCENT__", profile.accent).replace("__ACCENT_DARK__", profile.accent_dark)
    area_label = _e(lead.area) if lead.area else "your area"
    title = f"{_e(lead.name)} | {_e(profile.title)} in {area_label}"
    cards = "\n".join(f'<div class="card"><h3>{_e(item)}</h3></div>' for item in copy.services)
    proof = "\n".join(
        f'<li><span class="tick" aria-hidden="true">&#10003;</span><span>{_e(item)}</span></li>'
        for item in copy.proof
    )
    faq = "\n".join(
        f"<details><summary>{_e(question)}</summary><p>{_e(answer)}</p></details>"
        for question, answer in copy.faq
    )
    address = ""
    if lead.address or lead.postcode:
        joined = _e(", ".join(part for part in (lead.address, lead.postcode) if part))
        address = f'<address class="addr">{joined}</address>'
    footer = (
        "This page is a demonstration, not a live site. "
        f"Built by {_e(settings.brand_name)} as a concept for {_e(lead.name)}. "
        "It is not affiliated with or endorsed by them. "
        "No registration, insurance or review claims are made here."
    )
    return "\n".join(
        (
            _page_head(
                profile,
                title,
                _e(lead.name),
                area_label,
                css,
                _schema(lead, dial, website),
            ),
            _page_header(
                lead,
                profile,
                copy,
                area_label,
                _header_contact(lead, dial),
                primary,
                secondary,
                proof,
            ),
            _page_main(cards, faq, _contact_body(lead, dial), address, primary, secondary),
            '<footer class="wrap">',
            f"  <p>{footer}</p>",
            "</footer>",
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
    if _e(lead.name) not in source:
        problems.append("business name not present")
    if "<script src=" in lowered:
        problems.append("external script found")
    if "{{" in source:
        problems.append("unrendered template token")
    if tel_href(lead.phone) and _e(tel_href(lead.phone)) not in source:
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
