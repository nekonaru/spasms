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
_FORMULA_PREFIXES = ("=", "+", "-", "@", "|", "%")


def _safe_detail(detail: str) -> str:
    """Neutralize spreadsheet formula injection in server-supplied text."""
    if detail[:1] in _FORMULA_PREFIXES:
        return "'" + detail
    return detail


class CsvResultLog:
    """CSV writer that flushes after every result.

    With ``append=False`` the file is truncated and a fresh header is
    written. With ``append=True`` existing rows are kept, and a missing
    trailing newline (for example after an interrupted transfer) is
    repaired before the first new row so rows never glue together.
    """

    def __init__(self, path: str | Path, append: bool = False):
        self._path = Path(path)
        existing_size = self._path.stat().st_size if self._path.exists() else 0
        keep_existing = append and existing_size > 0
        self._handle = self._path.open("a" if append else "w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._handle)
        if keep_existing:
            if not self._ends_with_newline():
                self._handle.write("\n")
                self._handle.flush()
        else:
            self._writer.writerow(LOG_FIELDS)
            self._handle.flush()

    def _ends_with_newline(self) -> bool:
        with self._path.open("rb") as probe:
            probe.seek(-1, 2)
            return probe.read(1) == b"\n"

    def write(self, result: SendResult) -> None:
        self._writer.writerow(
            [result.number, result.status, _safe_detail(result.detail), result.attempts]
        )
        self._handle.flush()

    def close(self) -> None:
        self._handle.close()

    def __enter__(self) -> "CsvResultLog":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


def load_completed_numbers(path: str | Path, allow_intl: bool = False) -> set[str]:
    """Return normalized numbers with at least one OK row in the log."""
    log_path = Path(path)
    if not log_path.exists():
        return set()
    completed: set[str] = set()
    with log_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            raw_number = (row.get("number") or "").strip()
            status = (row.get("status") or "").strip().upper()
            if not raw_number or status != "OK":
                continue
            try:
                completed.add(normalize_number(raw_number, allow_intl))
            except ValueError:
                continue
    return completed
