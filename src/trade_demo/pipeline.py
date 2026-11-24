"""Batch pipeline: intake, audit, render, bundle."""

from __future__ import annotations

import json
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from .auditor import audit_lead
from .config import Settings
from .fetcher import Fetcher, FetcherPool, HttpClient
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


def _reserved(root: Path) -> set[str]:
    return {entry.name for entry in root.iterdir() if entry.is_dir()}


def _audit_payload(report: AuditReport, slug: str, settings: Settings) -> str:
    payload = report.as_dict()
    payload["preview"] = {
        "slug": slug,
        "url": settings.preview_url(slug),
        "brand": settings.brand_name,
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def _write_bundle(
    lead: Lead,
    directory: Path,
    slug: str,
    settings: Settings,
    fetcher: HttpClient | None,
) -> BuildResult:
    report = audit_lead(lead, settings=settings, fetcher=fetcher)
    source = render_page(lead, settings=settings)
    problems = validate_page(source, lead)
    if problems:
        raise ValueError(f"rendered page for {lead.name!r} is invalid: {'; '.join(problems)}")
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


def build_bundle(
    lead: Lead,
    out_dir: Path | str,
    settings: Settings | None = None,
    fetcher: HttpClient | None = None,
    taken: set[str] | None = None,
) -> BuildResult:
    """Audit one lead and write ``index.html`` plus ``audit.json``."""
    settings = settings or Settings()
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    reserved = taken if taken is not None else _reserved(root)
    slug = unique_slug(make_slug(lead.name, lead.postcode), reserved)
    reserved.add(slug)
    return _write_bundle(lead, root / slug, slug, settings, fetcher)


def _plan(leads: Iterable[Lead], root: Path) -> list[tuple[Lead, str]]:
    """Reserve one deterministic slug per lead before any work starts."""
    reserved = _reserved(root)
    jobs: list[tuple[Lead, str]] = []
    for lead in leads:
        slug = unique_slug(make_slug(lead.name, lead.postcode), reserved)
        reserved.add(slug)
        jobs.append((lead, slug))
    return jobs


def _run_serial(
    jobs: list[tuple[Lead, str]], root: Path, settings: Settings, fetcher: HttpClient | None
) -> list[BuildResult]:
    owned = fetcher is None
    client = fetcher or Fetcher.from_settings(settings)
    try:
        return [_write_bundle(lead, root / slug, slug, settings, client) for lead, slug in jobs]
    finally:
        if owned:
            client.close()


def _run_parallel(
    jobs: list[tuple[Lead, str]], root: Path, settings: Settings, workers: int
) -> list[BuildResult]:
    with (
        FetcherPool.from_settings(settings) as pool,
        ThreadPoolExecutor(max_workers=min(workers, len(jobs))) as executor,
    ):
        futures = [
            executor.submit(_write_bundle, lead, root / slug, slug, settings, pool)
            for lead, slug in jobs
        ]
        return [future.result() for future in futures]


def run_pipeline(
    leads: Iterable[Lead],
    out_dir: Path | str,
    settings: Settings | None = None,
    fetcher: HttpClient | None = None,
    max_workers: int | None = None,
) -> list[BuildResult]:
    """Build every lead, reusing pooled connections and keeping input order.

    An injected ``fetcher`` is used on the calling thread only. Otherwise the
    batch audits concurrently with one keep-alive client per worker thread.
    """
    settings = settings or Settings()
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    jobs = _plan(leads, root)
    if not jobs:
        return []
    workers = max(1, settings.workers if max_workers is None else int(max_workers))
    if fetcher is not None or workers == 1 or len(jobs) == 1:
        return _run_serial(jobs, root, settings, fetcher)
    return _run_parallel(jobs, root, settings, workers)
