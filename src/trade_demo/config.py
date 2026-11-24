"""Runtime configuration loaded from the environment with safe defaults."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .normalize import normalize_host as normalize_domain

DEFAULT_BRAND = "Preview Studio"
DEFAULT_DATA_DIR_NAME = "trade-demo-engine"
DEFAULT_WORKERS = 4
MAX_WORKERS = 32


def default_data_dir(env: Mapping[str, str] | None = None) -> Path:
    """Respect ``TRADE_DEMO_DATA_DIR``, then ``XDG_DATA_HOME``, then the home dir."""
    source = os.environ if env is None else env
    override = (source.get("TRADE_DEMO_DATA_DIR") or "").strip()
    if override:
        return Path(override).expanduser()
    xdg = (source.get("XDG_DATA_HOME") or "").strip()
    root = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
    return root / DEFAULT_DATA_DIR_NAME


@dataclass(frozen=True, slots=True)
class Settings:
    """All deployment-specific values live here, never in templates."""

    brand_name: str = DEFAULT_BRAND
    base_domain: str = ""
    data_dir: Path = field(default_factory=default_data_dir)
    timeout_s: float = 5.0
    max_bytes: int = 400_000
    user_agent: str = "trade-demo-engine/1.0"
    workers: int = DEFAULT_WORKERS

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        source = os.environ if env is None else env
        brand = (source.get("BRAND_NAME") or "").strip() or DEFAULT_BRAND
        return cls(
            brand_name=brand,
            base_domain=normalize_domain(source.get("DEMO_BASE_DOMAIN") or ""),
            data_dir=default_data_dir(source),
            timeout_s=_positive_float(source.get("TRADE_DEMO_TIMEOUT_S"), 5.0),
            workers=min(
                MAX_WORKERS, _positive_int(source.get("TRADE_DEMO_WORKERS"), DEFAULT_WORKERS)
            ),
        )

    def preview_url(self, slug: str) -> str:
        """Return a deployed preview URL, or an empty string when unset."""
        if not self.base_domain or not slug:
            return ""
        return f"https://{slug}.{self.base_domain}"


def _positive_float(value: str | None, fallback: float) -> float:
    try:
        parsed = float(value or "")
    except (TypeError, ValueError):
        return fallback
    return parsed if parsed > 0 else fallback


def _positive_int(value: str | None, fallback: int) -> int:
    try:
        parsed = int(value or "")
    except (TypeError, ValueError):
        return fallback
    return parsed if parsed > 0 else fallback
