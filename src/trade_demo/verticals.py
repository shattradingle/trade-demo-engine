"""Declarative trade-vertical catalogue: the only place profile copy lives."""

from __future__ import annotations

from dataclasses import dataclass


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

FALLBACK_ACCENT = ("#e08a4b", "#8a4a1c")


def _fallback(trade: str) -> Vertical:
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
        accent=FALLBACK_ACCENT[0],
        accent_dark=FALLBACK_ACCENT[1],
    )


def profile_for(trade: str) -> Vertical:
    """Match a free-text trade to a profile, with a neutral fallback."""
    key = " ".join((trade or "").strip().lower().split())
    key = ALIASES.get(key, key)
    if key in VERTICALS:
        return VERTICALS[key]
    if key.endswith("s") and key[:-1] in VERTICALS:
        return VERTICALS[key[:-1]]
    return _fallback(trade)
