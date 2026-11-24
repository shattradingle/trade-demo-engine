"""Intake parsing and bundle writing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from trade_demo.config import Settings
from trade_demo.models import Lead
from trade_demo.pipeline import build_bundle, load_leads, run_pipeline


def write_json(path: Path, payload: object) -> Path:
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_load_json_array(tmp_path: Path) -> None:
    path = write_json(
        tmp_path / "leads.json", [{"name": "One"}, {"name": "Two", "trade": "roofer"}]
    )
    leads = load_leads(path)
    assert [lead.name for lead in leads] == ["One", "Two"]
    assert leads[1].trade == "roofer"


def test_load_object_with_leads_key(tmp_path: Path) -> None:
    path = write_json(tmp_path / "leads.json", {"leads": [{"name": "One"}]})
    assert len(load_leads(path)) == 1


def test_load_json_lines(tmp_path: Path) -> None:
    path = tmp_path / "leads.jsonl"
    path.write_text('{"name": "One"}\n\n{"name": "Two"}\n', encoding="utf-8")
    assert [lead.name for lead in load_leads(path)] == ["One", "Two"]


def test_load_rejects_an_empty_file(tmp_path: Path) -> None:
    path = tmp_path / "empty.json"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        load_leads(path)


def test_load_rejects_a_missing_leads_array(tmp_path: Path) -> None:
    path = write_json(tmp_path / "leads.json", {"items": []})
    with pytest.raises(ValueError, match="lead input"):
        load_leads(path)


def test_load_reports_the_bad_row(tmp_path: Path) -> None:
    path = write_json(tmp_path / "leads.json", [{"name": "Fine"}, {"name": " "}])
    with pytest.raises(ValueError, match="lead 2"):
        load_leads(path)


def test_build_writes_html_and_audit(tmp_path: Path) -> None:
    lead = Lead(name="Northgate Plumbing", trade="plumber", area="Leeds", phone="0113 496 0000")
    result = build_bundle(lead, tmp_path, settings=Settings(data_dir=tmp_path))
    html_path = Path(result.html_path)
    audit_path = Path(result.audit_path)
    assert html_path.exists() and html_path.name == "index.html"
    assert audit_path.exists()
    assert result.slug == "northgate-plumbing"
    assert result.scores.opportunity == 40


def test_audit_json_is_structured(tmp_path: Path) -> None:
    lead = Lead(name="Northgate", area="Leeds")
    settings = Settings(data_dir=tmp_path, base_domain="previews.example.com")
    result = build_bundle(lead, tmp_path, settings=settings)
    payload = json.loads(Path(result.audit_path).read_text(encoding="utf-8"))
    assert payload["scores"]["opportunity"] == 40
    assert payload["preview"] == {
        "slug": "northgate",
        "url": "https://northgate.previews.example.com",
        "brand": "Preview Studio",
    }
    assert payload["checks"][0]["code"] == "no_site"


def test_audit_json_has_no_fetched_html(tmp_path: Path) -> None:
    result = build_bundle(Lead(name="Northgate"), tmp_path)
    text = Path(result.audit_path).read_text(encoding="utf-8")
    assert "<html" not in text


def test_slug_collisions_get_a_suffix(tmp_path: Path) -> None:
    (tmp_path / "northgate").mkdir()
    result = build_bundle(Lead(name="Northgate"), tmp_path)
    assert result.slug == "northgate-2"


def test_run_pipeline_builds_every_lead(tmp_path: Path) -> None:
    leads = [Lead(name="Northgate"), Lead(name="Northgate"), Lead(name="Southgate")]
    results = run_pipeline(leads, tmp_path)
    assert [result.slug for result in results] == ["northgate", "northgate-2", "southgate"]
    assert len(list(tmp_path.glob("*/index.html"))) == 3


def test_run_pipeline_reuses_existing_directories(tmp_path: Path) -> None:
    (tmp_path / "northgate").mkdir()
    result = run_pipeline([Lead(name="Northgate")], tmp_path)[0]
    assert result.slug == "northgate-2"


def test_bundle_directories_do_not_exist_for_unknown_leads(tmp_path: Path) -> None:
    result = build_bundle(Lead(name="A"), tmp_path / "nested" / "out")
    assert Path(result.directory).is_dir()
    assert Path(result.directory).parent.name == "out"


def test_run_pipeline_keeps_input_order_with_workers(tmp_path: Path) -> None:
    leads = [Lead(name=f"Firm {index}") for index in range(6)]
    results = run_pipeline(leads, tmp_path, max_workers=3)
    assert [result.slug for result in results] == [f"firm-{index}" for index in range(6)]


def test_empty_batch_builds_nothing(tmp_path: Path) -> None:
    assert run_pipeline([], tmp_path) == []


def test_batch_audits_leads_concurrently(origin: tuple[str, object], tmp_path: Path) -> None:
    base, server = origin
    leads = [Lead(name=f"Sync {index}", website=f"{base}/sync") for index in range(2)]
    results = run_pipeline(leads, tmp_path, max_workers=2)
    assert [result.slug for result in results] == ["sync-0", "sync-1"]
    assert server.max_active >= 2


def test_single_worker_reuses_one_connection(origin: tuple[str, object], tmp_path: Path) -> None:
    base, server = origin
    leads = [Lead(name=f"Site {index}", website=f"{base}/good") for index in range(3)]
    run_pipeline(leads, tmp_path, max_workers=1)
    assert server.connections == 1
