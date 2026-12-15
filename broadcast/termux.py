"""Export the Android contact list from Termux, for use as a contacts file.

This only reads and exports contacts as CSV rows (``nomor,nama``). It never
sends anything by itself: you review and edit the exported file, then pass
it to ``--contacts`` like any other contact file.

Requires the Termux:API app and the ``termux-api`` package:
``pkg install termux-api``. The command is ``termux-contact-list``.
"""

import csv
import io
import json
import subprocess
from dataclasses import dataclass
from typing import Callable

from .contacts import normalize_number

TERMUX_COMMAND = "termux-contact-list"
COMMAND_TIMEOUT = 30


class TermuxError(Exception):
    """The Termux contact command failed or returned unusable data."""


@dataclass(frozen=True)
class ExportedContact:
    number: str
    name: str


@dataclass(frozen=True)
class ExportResult:
    contacts: list[ExportedContact]
    invalid_count: int
    duplicate_count: int

    def to_csv(self) -> str:
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(["nomor", "nama"])
        for contact in self.contacts:
            writer.writerow([contact.number, contact.name])
        return buffer.getvalue()


def parse_termux_contacts(text: str) -> ExportResult:
    """Parse the JSON output of ``termux-contact-list``."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise TermuxError(f"contact list is not valid JSON: {exc}") from exc
    if not isinstance(data, list):
        raise TermuxError("contact list must be a JSON array")

    contacts: list[ExportedContact] = []
    seen: set[str] = set()
    invalid = 0
    duplicates = 0
    for item in data:
        if not isinstance(item, dict):
            invalid += 1
            continue
        raw_number = str(item.get("number") or "")
        name = " ".join(str(item.get("name") or "").split())
        try:
            number = normalize_number(raw_number)
        except ValueError:
            invalid += 1
            continue
        if number in seen:
            duplicates += 1
            continue
        seen.add(number)
        contacts.append(ExportedContact(number=number, name=name))
    return ExportResult(contacts=contacts, invalid_count=invalid, duplicate_count=duplicates)


def fetch_termux_contacts(
    runner: Callable[..., object] | None = None,
) -> ExportResult:
    """Run ``termux-contact-list`` and parse the result."""
    run = runner if runner is not None else subprocess.run
    try:
        completed = run(
            [TERMUX_COMMAND],
            capture_output=True,
            text=True,
            timeout=COMMAND_TIMEOUT,
            check=False,
        )
    except FileNotFoundError as exc:
        raise TermuxError(
            f"{TERMUX_COMMAND} not found. Install the Termux:API app and run 'pkg install termux-api'."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise TermuxError(f"{TERMUX_COMMAND} timed out after {COMMAND_TIMEOUT} seconds") from exc
    returncode = getattr(completed, "returncode", 0)
    if returncode != 0:
        stderr = (getattr(completed, "stderr", "") or "").strip()
        raise TermuxError(f"{TERMUX_COMMAND} failed with exit code {returncode}: {stderr[:200]}")
    return parse_termux_contacts(getattr(completed, "stdout", "") or "")
