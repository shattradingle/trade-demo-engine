"""CLI parsing, output modes and error exits."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from trade_demo.cli import main


def test_no_command_prints_help_and_returns_two(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 2
    assert "usage: trade-demo" in capsys.readouterr().out


def test_version_exits_cleanly() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["--version"])
    assert excinfo.value.code == 0


def test_verticals_lists_built_in_profiles(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["verticals"]) == 0
    output = capsys.readouterr().out
    assert "plumber" in output
    assert "locksmith" in output
    assert output.count("\n") == 5


def test_audit_json_output(origin: tuple[str, object], capsys: pytest.CaptureFixture[str]) -> None:
    base, _server = origin
    code = main(["audit", "--url", f"{base}/good", "--name", "Northgate", "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["scores"]["opportunity"] == 0
    assert payload["site"]["status"] == 200


def test_audit_without_a_website(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["audit", "--name", "No Site", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["checks"][0]["code"] == "no_site"
    assert payload["scores"]["opportunity"] == 40


def test_audit_human_output(origin: tuple[str, object], capsys: pytest.CaptureFixture[str]) -> None:
    base, _server = origin
    assert main(["audit", "--url", f"{base}/old", "--name", "Old Trade"]) == 0
    output = capsys.readouterr().out
    assert "opportunity" in output
    assert "gaps:" in output


def test_build_command_writes_a_bundle(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(
        [
            "build",
            "--name",
            "Northgate",
            "--trade",
            "roofer",
            "--area",
            "Leeds",
            "--phone",
            "0113 496 0000",
            "--out",
            str(tmp_path),
            "--json",
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert len(payload) == 1
    assert Path(payload[0]["html"]).exists()


def test_build_human_output(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["build", "--name", "Northgate", "--out", str(tmp_path)])
    assert code == 0
    output = capsys.readouterr().out
    assert "northgate" in output
    assert "nothing was sent" in output


def test_run_batch_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = tmp_path / "leads.json"
    source.write_text(json.dumps([{"name": "One"}, {"name": "Two", "trade": "hvac"}]))
    code = main(["run", "--input", str(source), "--out", str(tmp_path / "out"), "--json"])
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert [item["slug"] for item in payload] == ["one", "two"]
    assert (tmp_path / "out" / "two" / "index.html").exists()


def test_run_rejects_a_missing_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["run", "--input", str(tmp_path / "absent.json")]) == 1
    assert "error:" in capsys.readouterr().err


def test_run_rejects_invalid_lead_data(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    source = tmp_path / "leads.json"
    source.write_text(json.dumps([{"name": ""}]))
    assert main(["run", "--input", str(source), "--out", str(tmp_path / "out")]) == 1
    assert "lead 1" in capsys.readouterr().err


def test_unknown_command_exits_two() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["nonsense"])
    assert excinfo.value.code == 2
