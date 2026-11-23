"""Vertical profiles, conversion copy and the single deterministic stylesheet."""

from __future__ import annotations

from dataclasses import dataclass

from .models import Lead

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
class Vertical:
    key: str
    title: str
    service: str
    tagline: str
    services: tuple[str, ...]
    proof: tuple[str, ...]
    faq: tuple[tuple[str, str], ...]
    accent: str
    accent_dark: str


@dataclass(frozen=True, slots=True)
class Copy:
    tagline: str
    intro: str
    services: tuple[str, ...]
    proof: tuple[str, ...]
    faq: tuple[tuple[str, str], ...]


VERTICALS: dict[str, Vertical] = {
    "plumber": Vertical(
        key="plumber",
        title="Plumber & Heating Engineer",
        service="plumbing and heating",
        tagline="Leaks, boilers and blocked drains, sorted properly the first time.",
        services=(
            "Emergency leaks and burst pipes",
            "Boiler service and repair",
            "Blocked drains, sinks and toilets",
            "Taps, showers and bathroom fitting",
        ),
        proof=(
            "Call and describe the problem in plain words.",
            "Get a clear price before any work starts.",
            "The area is left clean when the job is done.",
        ),
        faq=(
            (
                "What counts as an emergency?",
                "Burst pipes, active leaks and no heating. Call and say what is happening.",
            ),
            (
                "How is the price set?",
                "The job is described on the phone, then a fixed price is agreed before work.",
            ),
            (
                "Do you fit parts supplied by the customer?",
                "Ask when you call. It depends on the part and the job.",
            ),
        ),
        accent="#f2a63b",
        accent_dark="#8a4b06",
    ),
    "electrician": Vertical(
        key="electrician",
        title="Electrician",
        service="electrical work",
        tagline="Faults found, fixed and tested. No guesswork.",
        services=(
            "Fault finding and rewiring",
            "Fuse board and consumer unit upgrades",
            "Sockets, lighting and outdoor power",
            "Landlord inspection and testing",
        ),
        proof=(
            "Every fault is traced before anything is replaced.",
            "The price is agreed before the van is loaded.",
            "Test results are explained in plain English.",
        ),
        faq=(
            (
                "The power keeps tripping. Can you help?",
                "Yes. Describe what trips and when it started when you call.",
            ),
            (
                "Do you work on commercial premises?",
                "Ask when you call with the address and the size of the job.",
            ),
            (
                "Can you fit a smart thermostat?",
                "Usually. Tell us the boiler and thermostat model first.",
            ),
        ),
        accent="#f5c542",
        accent_dark="#7a5b00",
    ),
    "roofer": Vertical(
        key="roofer",
        title="Roofer",
        service="roofing",
        tagline="Storm damage, leaks and tired roofs. Dry and done.",
        services=(
            "Leak repair and storm damage",
            "Flat and pitched roof replacement",
            "Guttering, fascia and soffits",
            "Chimney and lead work",
        ),
        proof=(
            "The roof is inspected before a price is given.",
            "The scope is written down, not guessed at.",
            "Access and cleanup are part of the job.",
        ),
        faq=(
            (
                "Can you find a leak without pulling the roof apart?",
                "Often. The first visit is for inspection and a price.",
            ),
            (
                "Do you handle insurance work?",
                "Ask when you call. Bring the claim reference if you have one.",
            ),
            (
                "How long does a roof replacement take?",
                "It depends on size and access. A date range is agreed upfront.",
            ),
        ),
        accent="#4f8f6b",
        accent_dark="#1e5c3f",
    ),
    "locksmith": Vertical(
        key="locksmith",
        title="Locksmith",
        service="locks and security",
        tagline="Locked out or upgrading security. Sorted on the day.",
        services=(
            "Emergency lockouts",
            "Lock changes and upgrades",
            "uPVC door and window repairs",
            "Key cutting and spare keys",
        ),
        proof=(
            "Call with the door type and the problem.",
            "The price is confirmed before the lock is touched.",
            "The door is tested with you before the job is closed.",
        ),
        faq=(
            (
                "I am locked out now. What do I need?",
                "Your address, the door type and whether the key is lost or stuck.",
            ),
            (
                "Will the door be damaged?",
                "The aim is always a non-destructive entry. Ask on the call.",
            ),
            (
                "Can you change the locks after a move?",
                "Yes. Tell us how many doors and the lock type.",
            ),
        ),
        accent="#6c7ae0",
        accent_dark="#3341a8",
    ),
    "hvac": Vertical(
        key="hvac",
        title="Heating & Cooling Engineer",
        service="heating and cooling",
        tagline="Air con, heat pumps and ventilation fitted and serviced.",
        services=(
            "Air conditioning installation",
            "Heat pump service and repair",
            "Ventilation and extractor fans",
            "Breakdown call-outs",
        ),
        proof=(
            "The system is assessed before a unit is quoted.",
            "Running costs are explained without jargon.",
            "Service dates are agreed around your hours.",
        ),
        faq=(
            (
                "My air con is blowing warm air. Can it be fixed?",
                "Usually. Note the make, model and what changed before calling.",
            ),
            (
                "Do you service systems you did not install?",
                "Ask when you call with the make and model.",
            ),
            (
                "How often should a heat pump be serviced?",
                "The manufacturer sets the interval. Check the manual and ask us.",
            ),
        ),
        accent="#4aa8c9",
        accent_dark="#0d6079",
    ),
}

ALIASES: dict[str, str] = {
    "plumbing": "plumber",
    "heating": "plumber",
    "gas": "plumber",
    "electrical": "electrician",
    "electricians": "electrician",
    "roofing": "roofer",
    "roof": "roofer",
    "locks": "locksmith",
    "air conditioning": "hvac",
    "aircon": "hvac",
    "heating and cooling": "hvac",
    "ventilation": "hvac",
}


def profile_for(trade: str) -> Vertical:
    """Match a free-text trade to a profile, with a neutral fallback."""
    key = " ".join((trade or "").strip().lower().split())
    key = ALIASES.get(key, key)
    if key in VERTICALS:
        return VERTICALS[key]
    if key.endswith("s") and key[:-1] in VERTICALS:
        return VERTICALS[key[:-1]]
    title = (trade or "Local Trade").strip().title()
    noun = title.lower() or "local trade"
    return Vertical(
        key="general",
        title=title,
        service=f"{noun} work",
        tagline=f"Local {noun.removeprefix('local ')} work, quoted clearly before it starts.",
        services=(
            f"{title} repairs",
            f"{title} installations",
            "Call-outs and small jobs",
            "Quotes and planned work",
        ),
        proof=(
            "Describe the job in plain words.",
            "Get a clear price before work starts.",
            "The work area is left clean.",
        ),
        faq=(
            ("How do I get a price?", "Call with the job, the location and any photos you have."),
            (
                "Do you take small jobs?",
                "Ask when you call. Small jobs are often fitted around larger work.",
            ),
            (
                "Which areas are covered?",
                "The area is confirmed on the call before a visit is booked.",
            ),
        ),
        accent="#e08a4b",
        accent_dark="#8a4a1c",
    )


def copy_for(lead: Lead) -> Copy:
    """Build conversion copy without inventing credentials or claims."""
    profile = profile_for(lead.trade)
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
