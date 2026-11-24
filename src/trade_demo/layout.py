"""HTML fragments and the contact-link builder for preview pages."""

from __future__ import annotations

import html
from dataclasses import dataclass

from .models import Lead, tel_href
from .normalize import mailto_href, safe_url
from .templates import Copy
from .verticals import Vertical

FOOTER = (
    "This page is a demonstration, not a live site. "
    "Built by {brand} as a concept for {name}. "
    "It is not affiliated with or endorsed by them. "
    "No registration, insurance or review claims are made here."
)


def esc(value: object) -> str:
    """Escape one value for HTML text or a quoted attribute."""
    return html.escape(str(value), quote=True)


def anchor(href: str, label: str, css: str = "", rel: str = "") -> str:
    """Build one anchor; empty class and rel values are omitted."""
    attributes = f' class="{esc(css)}"' if css else ""
    attributes += f' href="{esc(href)}"'
    if rel:
        attributes += f' rel="{esc(rel)}"'
    return f"<a{attributes}>{esc(label)}</a>"


@dataclass(frozen=True, slots=True)
class Contact:
    """Resolve the best available contact route once, then reuse it."""

    phone: str = ""
    email: str = ""
    website: str = ""

    @classmethod
    def from_lead(cls, lead: Lead) -> Contact:
        return cls(
            phone=lead.phone,
            email=lead.email,
            website=safe_url(lead.website),
        )

    @property
    def dial(self) -> str:
        return tel_href(self.phone)

    @property
    def mailto(self) -> str:
        return mailto_href(self.email)

    @property
    def primary(self) -> str:
        if self.dial:
            return anchor(self.dial, f"Call {self.phone}", "btn primary")
        if self.mailto:
            return anchor(self.mailto, "Email for a quote", "btn primary")
        return anchor("#contact", "Request a quote", "btn primary")

    @property
    def secondary(self) -> str:
        if self.dial and self.mailto:
            return anchor(self.mailto, "Email instead", "btn ghost")
        if self.website:
            return anchor(self.website, "Current site", "btn ghost", rel="noopener")
        if self.mailto:
            return anchor(self.mailto, "Email", "btn ghost")
        return anchor("#services", "See services", "btn ghost")

    def header_link(self) -> str:
        if self.dial:
            return anchor(self.dial, self.phone)
        if self.mailto:
            return anchor(self.mailto, self.email)
        return "Local enquiries"

    def sentence(self) -> str:
        if self.dial:
            return f"<p>Call {anchor(self.dial, self.phone)} for a quote or a call-out.</p>"
        if self.mailto:
            return f"<p>Email {anchor(self.mailto, self.email)} for a quote.</p>"
        return "<p>Reply to the outreach message with the job and a good time to talk.</p>"


def page_head(
    profile: Vertical, title: str, business: str, area_label: str, css: str, schema: str
) -> str:
    return f"""<!doctype html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<meta name="theme-color" content="{esc(profile.accent)}">
<meta name="robots" content="noindex, nofollow">
<title>{esc(title)}</title>
<meta
  name="description"
  content="{esc(business)} provides {esc(profile.service)} around {esc(area_label)}."
>
<link rel="icon" href="data:,">
<style>
{css}
</style>
<script type="application/ld+json">{schema}</script>
</head>"""


def page_header(
    lead: Lead,
    profile: Vertical,
    copy: Copy,
    area_label: str,
    contact: Contact,
    primary: str,
    secondary: str,
    proof: str,
) -> str:
    return f"""<body>
<div class="ribbon">Preview concept built for <strong>{esc(lead.name)}</strong>.
  Not a live site.</div>
<header>
  <div class="wrap">
    <div class="brand">
      <span class="brand-name">{esc(lead.name)}</span>
      <span class="header-call">{contact.header_link()}</span>
    </div>
    <p class="eyebrow">{esc(profile.title)} &middot; {esc(area_label)}</p>
    <h1>{esc(lead.name)}</h1>
    <p class="lede">{esc(copy.tagline)}</p>
    <div class="cta-row">
      {primary}
      {secondary}
    </div>
    <p class="note">{esc(copy.intro)}</p>
    <ul class="proof">
{proof}
    </ul>
  </div>
</header>"""


def page_main(
    cards: str,
    faq: str,
    contact: Contact,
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
        {contact.sentence()}
        {address}
        <div class="cta-row">{primary}{secondary}</div>
      </div>
    </div>
  </section>
</main>"""


def page_footer(brand: str, name: str) -> str:
    text = FOOTER.format(brand=esc(brand), name=esc(name))
    return f'<footer class="wrap">\n  <p>{text}</p>\n</footer>'


def service_cards(items: tuple[str, ...]) -> str:
    return "\n".join(f'<div class="card"><h3>{esc(item)}</h3></div>' for item in items)


def proof_items(items: tuple[str, ...]) -> str:
    return "\n".join(
        f'<li><span class="tick" aria-hidden="true">&#10003;</span><span>{esc(item)}</span></li>'
        for item in items
    )


def faq_items(pairs: tuple[tuple[str, str], ...]) -> str:
    return "\n".join(
        f"<details><summary>{esc(question)}</summary><p>{esc(answer)}</p></details>"
        for question, answer in pairs
    )


def address_block(lead: Lead) -> str:
    parts = (lead.address, lead.postcode)
    if not any(parts):
        return ""
    joined = esc(", ".join(part for part in parts if part))
    return f'<address class="addr">{joined}</address>'
