#!/usr/bin/env python3
"""Local verification: byte-compile, run the test suite, scan for dashes.

Usage:
    python3 scripts/verify.py              full check (compile, tests, dashes)
    python3 scripts/verify.py --skip-tests compile and dash scan only

Exits non-zero when any step fails. This script is what the pre-commit
hook runs, and CI runs the same steps.
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "htmlcov"}
FORBIDDEN = {chr(0x2014): "em dash", chr(0x2013): "en dash"}


def decode_text(data: bytes) -> str | None:
    """Return the text when the file is UTF-8 without NUL bytes, else None."""
    if b"\x00" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def run_step(label: str, command: list[str]) -> bool:
    print(f"== {label}: {' '.join(command)}", flush=True)
    completed = subprocess.run(command, cwd=ROOT)
    print(f"== {label}: {'PASS' if completed.returncode == 0 else 'FAIL'}", flush=True)
    return completed.returncode == 0


def check_dashes() -> bool:
    offenders: list[str] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.relative_to(ROOT).parts):
            continue
        try:
            text = decode_text(path.read_bytes())
        except OSError:
            continue
        if text is None:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            for char, name in FORBIDDEN.items():
                if char in line:
                    offenders.append(f"{path.relative_to(ROOT)}:{number}: contains {name}")
    if offenders:
        print("== dash scan: FAIL")
        for offender in offenders:
            print(offender)
        return False
    print("== dash scan: PASS (no em dash or en dash)")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local verification steps")
    parser.add_argument("--skip-tests", action="store_true", help="Skip the unit test suite")
    args = parser.parse_args()

    ok = run_step(
        "byte-compile",
        [sys.executable, "-m", "compileall", "-q", "broadcast", "spam_sms.py", "scripts"],
    )
    if not args.skip_tests:
        ok = run_step(
            "unit tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests"]
        ) and ok
    ok = check_dashes() and ok
    print("VERIFY:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
