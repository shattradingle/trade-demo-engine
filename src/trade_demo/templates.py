"""Conversion copy and the single deterministic stylesheet."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from .models import Lead
from .verticals import VERTICALS as VERTICALS
from .verticals import Vertical as Vertical
from .verticals import profile_for as profile_for

CSS = """
:root{
  --ink:#111a22;--muted:#5d6974;--paper:#f7f4ee;--card:#fff;--line:#e4ded3;
  --accent:__ACCENT__;--accent-dark:__ACCENT_DARK__;--night:#111a22;--white:#fff;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--paper);color:var(--ink);line-height:1.55;
  font-family:ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  -webkit-font-smoothing:antialiased;padding-bottom:78px}
a{color:inherit}
.wrap{width:100%;max-width:760px;margin:0 auto;padding:0 18px}
.ribbon{position:sticky;top:0;z-index:20;background:var(--night);color:#ffd9a0;
  font-size:12.5px;padding:9px 16px;text-align:center;border-bottom:1px solid #2b3742}
.ribbon strong{color:#fff}
header{padding:34px 0 28px;border-bottom:1px solid var(--line)}
.brand{display:flex;align-items:center;justify-content:space-between;gap:14px;
  flex-wrap:wrap;margin-bottom:26px}
.brand-name{font-weight:750;letter-spacing:-.02em}
.header-call{font-size:14px;color:var(--muted)}
.header-call a{font-weight:700;text-decoration:none;white-space:nowrap}
.eyebrow{margin:0;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
h1{font-size:clamp(31px,8.4vw,50px);line-height:1.02;letter-spacing:-.035em;margin:10px 0 12px}
.lede{font-size:18px;color:#33404b;margin:0;max-width:32em}
.cta-row{display:flex;flex-wrap:wrap;gap:10px;margin-top:24px}
.btn{display:inline-flex;align-items:center;justify-content:center;
  padding:13px 18px;border-radius:999px;text-decoration:none;font-weight:650;font-size:15px;
  border:1px solid transparent;min-height:48px}
.btn.primary{background:var(--ink);color:#fff}
.btn.accent{background:var(--accent);color:#1d1607;border-color:var(--accent-dark)}
.btn.ghost{border-color:#cfc7ba;background:#fff;color:var(--ink)}
.note{margin:18px 0 0;color:var(--muted);font-size:14.5px;max-width:40em}
.proof{list-style:none;padding:0;margin:22px 0 0;display:grid;gap:8px}
.proof li{display:flex;gap:9px;align-items:flex-start;font-size:14.5px;color:#33404b}
.tick{flex:0 0 18px;width:18px;height:18px;border-radius:50%;background:var(--accent);
  color:#1d1607;display:grid;place-items:center;font-size:11px;font-weight:800;margin-top:2px}
section{padding:32px 0;border-bottom:1px solid var(--line)}
h2{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);margin:0 0 16px}
.grid{display:grid;grid-template-columns:1fr;gap:10px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:17px}
.card h3{margin:0;font-size:16px;letter-spacing:-.01em}
.steps{display:grid;gap:10px}
.step{display:flex;gap:14px;align-items:flex-start;background:var(--card);
  border:1px solid var(--line);border-radius:14px;padding:15px 16px}
.step b{display:inline-flex;align-items:center;justify-content:center;flex:0 0 28px;
  width:28px;height:28px;border-radius:50%;background:var(--accent);color:#1d1607;font-size:13px}
.step p{margin:0;font-size:14.5px;color:#33404b}
.faq{display:grid;gap:8px}
details{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
summary{cursor:pointer;font-weight:650;font-size:14.5px}
details p{margin:8px 0 0;font-size:14.5px;color:#33404b}
.contact{background:var(--night);color:#f9f4e9;border-radius:18px;padding:26px;margin:4px 0 0}
.contact h2{color:#ffd9a0;margin-bottom:10px}
.contact p{margin:0 0 16px;color:#cfd6dc;font-size:14.5px}
.contact .btn.primary{background:var(--accent);color:#1d1607}
.contact a{color:#ffd9a0}
.addr{margin:16px 0 0;color:#aab6c0;font-size:13.5px;font-style:normal}
footer{padding:26px 0 42px;color:var(--muted);font-size:12px;line-height:1.6}
.callbar{position:fixed;left:0;right:0;bottom:0;z-index:30;display:flex;gap:10px;
  background:#fff;border-top:1px solid var(--line);padding:10px 14px;
  box-shadow:0 -8px 24px rgba(17,26,34,.06)}
.callbar .btn{flex:1;padding:11px 10px;font-size:14px}
.callbar .btn.primary{flex:1.6}
@media(min-width:640px){
  .grid{grid-template-columns:1fr 1fr}
  .steps{grid-template-columns:repeat(3,1fr)}
  body{padding-bottom:0}
  .callbar{display:none}
}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
""".strip()


@dataclass(frozen=True, slots=True)
class Copy:
    tagline: str
    intro: str
    services: tuple[str, ...]
    proof: tuple[str, ...]
    faq: tuple[tuple[str, str], ...]


@lru_cache(maxsize=64)
def _themed_css(accent: str, accent_dark: str) -> str:
    return CSS.replace("__ACCENT__", accent).replace("__ACCENT_DARK__", accent_dark)


def themed_css(profile: Vertical) -> str:
    """Return the stylesheet for a palette, cached per colour pair."""
    return _themed_css(profile.accent, profile.accent_dark)


def copy_for(lead: Lead, profile: Vertical | None = None) -> Copy:
    """Build conversion copy without inventing credentials or claims."""
    profile = profile or profile_for(lead.trade)
    area = lead.area or "the local area"
    intro = (
        f"{lead.name} handles {profile.service} across {area}. "
        "Call with the job and get a clear price before any work starts."
    )
    return Copy(
        tagline=profile.tagline,
        intro=intro,
        services=profile.services,
        proof=profile.proof,
        faq=profile.faq,
    )
