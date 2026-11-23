"""Batch pipeline: intake, audit, render, bundle."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .auditor import audit_lead
from .config import Settings
from .fetcher import Fetcher
from .models import AuditReport, BuildResult, Lead, unique_slug
from .models import slugify as make_slug
from .renderer import render_page, validate_page


def load_leads(path: Path | str) -> list[Lead]:
    """Read a JSON array, an object with a ``leads`` key, or JSON Lines."""
    source = Path(path)
    text = source.read_text(encoding="utf-8")
    if not text.strip():
        raise ValueError(f"{source} is empty")
    if source.suffix.lower() in {".jsonl", ".ndjson"}:
        raw_items = [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        payload: Any = json.loads(text)
        raw_items = payload.get("leads") if isinstance(payload, dict) else payload
    if not isinstance(raw_items, list):
        raise ValueError("lead input must be a JSON array or an object with a 'leads' array")
    leads: list[Lead] = []
    for index, item in enumerate(raw_items):
        try:
            leads.append(Lead.from_mapping(item))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"lead {index + 1}: {exc}") from exc
    return leads


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(path)


def _audit_payload(report: AuditReport, slug: str, settings: Settings) -> str:
    payload = report.as_dict()
    payload["preview"] = {
        "slug": slug,
        "url": settings.preview_url(slug),
        "brand": settings.brand_name,
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def build_bundle(
    lead: Lead,
    out_dir: Path | str,
    settings: Settings | None = None,
    fetcher: Fetcher | None = None,
    taken: set[str] | None = None,
) -> BuildResult:
    """Audit one lead and write ``index.html`` plus ``audit.json``."""
    settings = settings or Settings()
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    reserved = (
        taken if taken is not None else {entry.name for entry in root.iterdir() if entry.is_dir()}
    )
    slug = unique_slug(make_slug(lead.name, lead.postcode), reserved)
    reserved.add(slug)

    report = audit_lead(lead, settings=settings, fetcher=fetcher)
    source = render_page(lead, settings=settings)
    problems = validate_page(source, lead)
    if problems:
        raise ValueError(f"rendered page for {lead.name!r} is invalid: {'; '.join(problems)}")

    directory = root / slug
    _write(directory / "index.html", source)
    _write(directory / "audit.json", _audit_payload(report, slug, settings))
    return BuildResult(
        name=lead.name,
        slug=slug,
        directory=str(directory),
        html_path=str(directory / "index.html"),
        audit_path=str(directory / "audit.json"),
        scores=report.scores,
    )


def run_pipeline(
    leads: Iterable[Lead],
    out_dir: Path | str,
    settings: Settings | None = None,
    fetcher: Fetcher | None = None,
) -> list[BuildResult]:
    """Build every lead, reusing one HTTP client and one slug reservation set."""
    settings = settings or Settings()
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    taken = {entry.name for entry in root.iterdir() if entry.is_dir()}
    owned = fetcher is None
    client = fetcher or Fetcher(
        timeout_s=settings.timeout_s,
        max_bytes=settings.max_bytes,
        user_agent=settings.user_agent,
    )
    results: list[BuildResult] = []
    try:
        for lead in leads:
            results.append(build_bundle(lead, root, settings=settings, fetcher=client, taken=taken))
    finally:
        if owned:
            client.close()
    return results
