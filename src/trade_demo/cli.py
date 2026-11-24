"""Command line entry point for the trade demo engine."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .auditor import audit_lead
from .config import Settings
from .models import AuditReport, BuildResult, Lead
from .pipeline import load_leads, run_pipeline
from .preview import serve
from .templates import VERTICALS


def _output_dir(value: str | None, settings: Settings) -> Path:
    return Path(value).expanduser() if value else settings.data_dir / "bundles"


def _print_report(report: AuditReport) -> None:
    scores = report.scores
    print(f"{report.lead.name} — opportunity {scores.opportunity}/100 ({scores.priority})")
    print(f"  mobile {scores.mobile} | conversion {scores.conversion} | search {scores.seo}")
    if report.site.url:
        state = f"HTTP {report.site.status}" if report.site.ok else report.site.error
        print(f"  site: {report.site.url} ({state})")
    findings = report.findings
    if not findings:
        print("  no gaps found")
        return
    print("  gaps:")
    for check in findings:
        print(f"    ! {check.code} +{check.points} ({check.severity}): {check.detail}")


def _print_results(results: list[BuildResult]) -> None:
    for result in results:
        print(f"{result.slug}: {result.directory}")
    print(f"built {len(results)} bundle(s) — nothing was sent")


def _emit(results: list[BuildResult], as_json: bool) -> None:
    if as_json:
        print(json.dumps([result.as_dict() for result in results], indent=2, sort_keys=True))
    else:
        _print_results(results)


def cmd_audit(args: argparse.Namespace) -> int:
    lead = Lead(
        name=args.name or "Website Audit",
        trade=args.trade,
        area=args.area,
        website=args.url or "",
    )
    report = audit_lead(lead, settings=Settings.from_env())
    if args.json:
        print(json.dumps(report.as_dict(), indent=2, sort_keys=True))
    else:
        _print_report(report)
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    lead = Lead(
        name=args.name,
        trade=args.trade,
        area=args.area,
        phone=args.phone,
        email=args.email,
        website=args.website,
        address=args.address,
        postcode=args.postcode,
    )
    settings = Settings.from_env()
    results = run_pipeline(
        [lead],
        _output_dir(args.out, settings),
        settings=settings,
        max_workers=args.workers,
    )
    _emit(results, args.json)
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    settings = Settings.from_env()
    leads = load_leads(Path(args.input).expanduser())
    results = run_pipeline(
        leads,
        _output_dir(args.out, settings),
        settings=settings,
        max_workers=args.workers,
    )
    _emit(results, args.json)
    return 0


def cmd_verticals(args: argparse.Namespace) -> int:
    for key, profile in VERTICALS.items():
        print(f"{key:<12} {profile.title}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    serve(Path(args.dir).expanduser(), host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trade-demo",
        description=(
            "Audit a local trade website, score the gap and compile a tailored static preview."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    audit = sub.add_parser("audit", help="audit one website and print the gap report")
    audit.add_argument("--url", help="homepage URL; omit to audit a business with no site")
    audit.add_argument("--name", default="", help="business name for the report")
    audit.add_argument("--trade", default="plumber")
    audit.add_argument("--area", default="")
    audit.add_argument("--json", action="store_true", help="print the full report JSON")
    audit.set_defaults(func=cmd_audit)

    build = sub.add_parser("build", help="audit and render one preview bundle")
    build.add_argument("--name", required=True)
    build.add_argument("--trade", default="plumber")
    build.add_argument("--area", default="")
    build.add_argument("--phone", default="")
    build.add_argument("--email", default="")
    build.add_argument("--website", default="")
    build.add_argument("--address", default="")
    build.add_argument("--postcode", default="")
    build.add_argument("--out", help="bundle root (default: data directory)")
    build.add_argument("--workers", type=int, default=None, help="parallel audit workers")
    build.add_argument("--json", action="store_true")
    build.set_defaults(func=cmd_build)

    run = sub.add_parser("run", help="batch build from a JSON or JSONL lead file")
    run.add_argument("--input", required=True)
    run.add_argument("--out", help="bundle root (default: data directory)")
    run.add_argument("--workers", type=int, default=None, help="parallel audit workers")
    run.add_argument("--json", action="store_true")
    run.set_defaults(func=cmd_run)

    verticals = sub.add_parser("verticals", help="list the built-in trade profiles")
    verticals.set_defaults(func=cmd_verticals)

    preview = sub.add_parser("serve", help="serve bundles read-only for a local review")
    preview.add_argument("--dir", required=True)
    preview.add_argument("--host", default="127.0.0.1")
    preview.add_argument("--port", type=int, default=8787)
    preview.set_defaults(func=cmd_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return 2
    try:
        return int(args.func(args))
    except KeyboardInterrupt:
        print("\nstopped", file=sys.stderr)
        return 130
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
