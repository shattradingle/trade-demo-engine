"""Typed domain objects shared by the audit, scoring and rendering stages."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

SEVERITY_BANDS = ((20, "high"), (10, "medium"), (0, "low"))


def _clean(value: object) -> str:
    return str(value).strip() if value is not None else ""


def _fold(value: str) -> str:
    text = unicodedata.normalize("NFKD", value)
    return text.encode("ascii", "ignore").decode("ascii").lower()


@dataclass(frozen=True, slots=True)
class Lead:
    """A local business to audit and build a preview for."""

    name: str
    trade: str = "plumber"
    area: str = ""
    phone: str = ""
    email: str = ""
    website: str = ""
    address: str = ""
    postcode: str = ""

    def __post_init__(self) -> None:
        for attribute in (
            "name",
            "trade",
            "area",
            "phone",
            "email",
            "website",
            "address",
            "postcode",
        ):
            object.__setattr__(self, attribute, _clean(getattr(self, attribute)))
        if not self.name:
            raise ValueError("lead name is required")

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> Lead:
        """Build a lead from a JSON object, ignoring unknown keys."""
        if not isinstance(raw, Mapping):
            raise TypeError("lead must be a mapping")
        return cls(
            name=_clean(raw.get("name")),
            trade=_clean(raw.get("trade")) or "plumber",
            area=_clean(raw.get("area")),
            phone=_clean(raw.get("phone")),
            email=_clean(raw.get("email")),
            website=_clean(raw.get("website")),
            address=_clean(raw.get("address")),
            postcode=_clean(raw.get("postcode")),
        )

    def as_dict(self) -> dict[str, str]:
        return {
            "name": self.name,
            "trade": self.trade,
            "area": self.area,
            "phone": self.phone,
            "email": self.email,
            "website": self.website,
            "address": self.address,
            "postcode": self.postcode,
        }


@dataclass(frozen=True, slots=True)
class SiteCheck:
    """Result of fetching one homepage. ``html`` never reaches JSON output."""

    url: str = ""
    ok: bool = False
    kind: str = "missing"
    status: int | None = None
    final_url: str = ""
    error: str = ""
    elapsed_ms: int = 0
    bytes: int = 0
    html: str = field(default="", repr=False, compare=False)


@dataclass(frozen=True, slots=True)
class Check:
    """One audited capability, passed or failed, with a gap weight."""

    code: str
    label: str
    points: int
    passed: bool
    detail: str

    @property
    def severity(self) -> str:
        if self.passed:
            return "none"
        for floor, name in SEVERITY_BANDS:
            if self.points >= floor:
                return name
        return "low"

    def as_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "label": self.label,
            "points": self.points,
            "passed": self.passed,
            "severity": self.severity,
            "detail": self.detail,
        }


@dataclass(frozen=True, slots=True)
class Scores:
    """Opportunity is bad news for the business, good news for the seller."""

    opportunity: int
    mobile: int
    conversion: int
    seo: int

    @property
    def priority(self) -> str:
        if self.opportunity >= 60:
            return "hot"
        if self.opportunity >= 35:
            return "warm"
        return "cold"

    def as_dict(self) -> dict[str, object]:
        return {
            "opportunity": self.opportunity,
            "mobile": self.mobile,
            "conversion": self.conversion,
            "seo": self.seo,
            "priority": self.priority,
        }


@dataclass(frozen=True, slots=True)
class AuditReport:
    """Everything a caller needs to explain and price the gap."""

    lead: Lead
    site: SiteCheck
    checks: tuple[Check, ...]
    scores: Scores

    @property
    def findings(self) -> tuple[Check, ...]:
        return tuple(sorted((c for c in self.checks if not c.passed), key=_finding_order))

    def as_dict(self) -> dict[str, object]:
        return {
            "business": {
                "name": self.lead.name,
                "trade": self.lead.trade,
                "area": self.lead.area,
                "website": self.lead.website,
            },
            "scores": self.scores.as_dict(),
            "site": {
                "url": self.site.url,
                "ok": self.site.ok,
                "kind": self.site.kind,
                "status": self.site.status,
                "final_url": self.site.final_url,
                "error": self.site.error,
                "elapsed_ms": self.site.elapsed_ms,
                "bytes": self.site.bytes,
            },
            "checks": [check.as_dict() for check in sorted(self.checks, key=_check_order)],
        }


@dataclass(frozen=True, slots=True)
class BuildResult:
    """A rendered preview bundle on disk."""

    name: str
    slug: str
    directory: str
    html_path: str
    audit_path: str
    scores: Scores

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "slug": self.slug,
            "directory": self.directory,
            "html": self.html_path,
            "audit": self.audit_path,
            "scores": self.scores.as_dict(),
        }


def _check_order(check: Check) -> tuple[bool, int, str]:
    return (check.passed, -check.points, check.code)


def _finding_order(check: Check) -> tuple[int, str]:
    return (-check.points, check.code)


def slugify(name: str, postcode: str = "", max_length: int = 48) -> str:
    """ASCII, lowercase, hyphenated folder name safe on every filesystem."""
    text = _fold(f"{name} {postcode}".strip())
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    text = re.sub(r"-{2,}", "-", text)
    if not text:
        return "business"
    if len(text) > max_length:
        text = text[:max_length].rstrip("-")
    return text or "business"


def unique_slug(base: str, taken: set[str]) -> str:
    """Return ``base`` or the first free ``base-N`` suffix."""
    candidate = base or "business"
    if candidate not in taken:
        return candidate
    index = 2
    while f"{candidate}-{index}" in taken:
        index += 1
    return f"{candidate}-{index}"


def tel_href(phone: str) -> str:
    """Convert common UK formats into an E.164 ``tel:`` link."""
    raw = (phone or "").strip()
    digits = re.sub(r"\D", "", raw)
    if not digits:
        return ""
    if digits.startswith("0044"):
        digits = "0" + digits[4:]
    elif digits.startswith("44") and len(digits) >= 12:
        digits = "0" + digits[2:]
    if digits.startswith("0"):
        return f"tel:+44{digits[1:]}"
    if raw.startswith("+"):
        return f"tel:+{digits}"
    return f"tel:+44{digits}"
