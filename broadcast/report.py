"""CSV result log and resume support.

The log holds one row per finished recipient. It contains phone numbers,
so callers keep it out of version control. Numbers are written in full in
the file (needed for resume) but masked on screen by the sender layer.
"""

import csv
from pathlib import Path

from .contacts import normalize_number
from .models import SendResult

LOG_FIELDS = ["number", "status", "detail", "attempts"]


class CsvResultLog:
    """Append-only CSV writer that flushes after every result."""

    def __init__(self, path: str | Path, append: bool = False):
        self._path = Path(path)
        self._needs_header = not (append and self._path.exists() and self._path.stat().st_size > 0)
        self._handle = self._path.open("a", newline="", encoding="utf-8")
        self._writer = csv.writer(self._handle)
        if self._needs_header:
            self._writer.writerow(LOG_FIELDS)
            self._handle.flush()

    def write(self, result: SendResult) -> None:
        self._writer.writerow([result.number, result.status, result.detail, result.attempts])
        self._handle.flush()

    def close(self) -> None:
        self._handle.close()

    def __enter__(self) -> "CsvResultLog":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


def load_completed_numbers(path: str | Path) -> set[str]:
    """Return normalized numbers whose latest recorded status is OK."""
    log_path = Path(path)
    if not log_path.exists():
        return set()
    latest: dict[str, str] = {}
    with log_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            raw_number = (row.get("number") or "").strip()
            status = (row.get("status") or "").strip().upper()
            if not raw_number or status not in {"OK", "GAGAL"}:
                continue
            try:
                normalized = normalize_number(raw_number)
            except ValueError:
                continue
            latest[normalized] = status
    return {number for number, status in latest.items() if status == "OK"}
