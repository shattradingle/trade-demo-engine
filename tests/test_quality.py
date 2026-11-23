"""Repository quality gates: size caps and public-data hygiene."""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_FILE_LINES = 350
MAX_FUNCTION_LINES = 80
SKIP_PARTS = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "build",
    "dist",
}
# Split deliberately: this file is scanned by the same rule it enforces.
BANNED = (
    "/home/" + "local" + "host",
    "local" + "_user",
    "local" + "host",
    "private" + "_token",
    ".my" + "day",
    ".d" + "sh",
    ".open" + "code",
    "linux" + "-x8664",
    "tail" + "net000",
    "example" + ".invalid",
    "demo" + "fix",
)


def python_files(*roots: str) -> list[Path]:
    files: list[Path] = []
    for root in roots:
        files.extend(
            path for path in (ROOT / root).rglob("*.py") if not set(path.parts) & SKIP_PARTS
        )
    return sorted(files)


def tracked_files() -> list[Path]:
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=ROOT,
            capture_output=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        result = None
    if result is not None and result.returncode == 0 and result.stdout:
        names = result.stdout.decode("utf-8", errors="replace").split("\0")
        return [ROOT / name for name in names if name]
    return [path for path in ROOT.rglob("*") if path.is_file() and not set(path.parts) & SKIP_PARTS]


def test_non_test_sources_stay_under_the_line_cap() -> None:
    oversized = []
    for path in python_files("src"):
        count = len(path.read_text(encoding="utf-8").splitlines())
        if count > MAX_FILE_LINES:
            oversized.append(f"{path.relative_to(ROOT)}:{count}")
    assert not oversized, oversized


def test_every_function_stays_under_the_line_cap() -> None:
    oversized = []
    for path in python_files("src", "tests"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = node.end_lineno - node.lineno + 1
                if length > MAX_FUNCTION_LINES:
                    oversized.append(f"{path.relative_to(ROOT)}:{node.name}:{length}")
    assert not oversized, oversized


def test_no_personal_or_outreach_tokens_are_tracked() -> None:
    problems = []
    for path in tracked_files():
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        lowered = text.lower()
        for index, token in enumerate(BANNED):
            if token in lowered:
                problems.append(f"{path.relative_to(ROOT)} contains banned token #{index}")
    assert not problems, problems


def test_the_suite_has_at_least_sixty_test_functions() -> None:
    count = 0
    for path in python_files("tests"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        count += sum(
            1
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
        )
    assert count >= 60, count
