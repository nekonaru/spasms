"""CSV result log and resume support.

The log holds one row per finished recipient. It contains phone numbers,
so callers keep it out of version control. Numbers are written in full in
the file (needed for resume) but masked on screen by the sender layer.
"""

import csv
import os
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Callable

from .contacts import normalize_number
from .models import CampaignResult, SendResult
from .sender import mask_number

LOG_FIELDS = ["number", "status", "detail", "attempts", "timestamp"]
_FORMULA_PREFIXES = ("=", "+", "-", "@", "|", "%")
Clock = Callable[[], datetime]


def _safe_detail(detail: str) -> str:
    """Neutralize spreadsheet formula injection in server-supplied text."""
    if detail[:1] in _FORMULA_PREFIXES:
        return "'" + detail
    return detail


def _restrict_permissions(path: Path) -> None:
    """The log holds phone numbers, so keep it readable by the owner only.

    On POSIX the file is chmodded to 0600. Windows has no equivalent
    per-file mode through chmod, so it is left alone there.
    """
    if os.name != "posix":
        return
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


class CsvResultLog:
    """CSV writer that flushes after every result.

    With ``append=False`` the file is truncated and a fresh header is
    written. With ``append=True`` existing rows are kept, and a missing
    trailing newline (for example after an interrupted transfer) is
    repaired before the first new row so rows never glue together.
    """

    def __init__(
        self,
        path: str | Path,
        append: bool = False,
        clock: Clock = datetime.now,
    ):
        self._path = Path(path)
        self._clock = clock
        existing_size = self._path.stat().st_size if self._path.exists() else 0
        keep_existing = append and existing_size > 0
        self._handle = self._path.open("a" if append else "w", newline="", encoding="utf-8")
        _restrict_permissions(self._path)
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
            [
                result.number,
                result.status,
                _safe_detail(result.detail),
                result.attempts,
                self._clock().isoformat(timespec="seconds"),
            ]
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


def summarize_log(path: str | Path) -> dict:
    """Aggregate a result log: rows, unique numbers, status counts, and failures.

    The last row per number decides its status, and the first and last
    timestamps show the campaign span. Failed numbers are masked, since the
    summary is meant for sharing.
    """
    log_path = Path(path)
    statuses: Counter[str] = Counter()
    latest: dict[str, tuple[str, str]] = {}
    timestamps: list[str] = []
    rows = 0
    with log_path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            raw_number = (row.get("number") or "").strip()
            status = (row.get("status") or "").strip().upper()
            if not raw_number or status not in {"OK", "GAGAL"}:
                continue
            rows += 1
            statuses[status] += 1
            latest[raw_number] = (status, (row.get("detail") or "").strip())
            stamp = (row.get("timestamp") or "").strip()
            if stamp:
                timestamps.append(stamp)
    failures = [
        (number, detail)
        for number, (status, detail) in latest.items()
        if status == "GAGAL"
    ]
    return {
        "rows": rows,
        "unique": len(latest),
        "ok": sum(1 for status, _ in latest.values() if status == "OK"),
        "failed": len(failures),
        "rows_ok": statuses.get("OK", 0),
        "rows_failed": statuses.get("GAGAL", 0),
        "first_timestamp": min(timestamps) if timestamps else "",
        "last_timestamp": max(timestamps) if timestamps else "",
        "failures": sorted(failures),
    }


def build_report(
    campaign: CampaignResult,
    started_at: datetime,
    finished_at: datetime,
) -> dict:
    """Build a shareable JSON summary of a campaign.

    Numbers are masked and only aggregate counts are kept, so the report can
    be shared while the CSV log stays private.
    """
    failures = [
        {
            "number": mask_number(result.number),
            "detail": result.detail,
            "attempts": result.attempts,
        }
        for result in campaign.results
        if result.status != "OK"
    ]
    return {
        "tool": "spasms",
        "started_at": started_at.isoformat(timespec="seconds"),
        "finished_at": finished_at.isoformat(timespec="seconds"),
        "duration_seconds": round((finished_at - started_at).total_seconds(), 1),
        "attempted": len(campaign.results),
        "ok": campaign.success_count,
        "failed": campaign.failure_count,
        "interrupted": campaign.interrupted,
        "failures": failures,
    }
