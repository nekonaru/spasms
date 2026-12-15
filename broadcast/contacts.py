"""Loading and normalization of recipient phone numbers.

Accepted input comes from a CSV file (a ``nomor``/``number``/``phone``/
``target`` column, other columns are ignored) or a plain text file with one
number per line. Files may use UTF-8 with or without a BOM and LF or CRLF
line endings, so a file created on Windows also works in Termux.

Numbers are normalized to the international form without a leading plus
sign, for example ``6281234567890``. Only Indonesian mobile numbers are
accepted.
"""

import csv
import io
import os
import re
from pathlib import Path

from .models import ContactLoad, InvalidRow

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_LINES = 20_000
MAX_LINE_LENGTH = 4_096
MAX_NUMBERS = 10_000

_HEADER_NAMES = {"nomor", "number", "phone", "target", "no_hp", "nohp", "hp"}
_MOBILE_RE = re.compile(r"^628\d{7,11}$")
_NON_DIGIT_RE = re.compile(r"[^0-9]")


def normalize_number(raw: str) -> str:
    """Normalize one Indonesian mobile number to ``62...`` form.

    Raises ValueError with a short reason when the input is not a plausible
    Indonesian mobile number.
    """
    text = raw.strip()
    if not text:
        raise ValueError("empty number")
    if text.startswith("+"):
        text = text[1:]
    digits = _NON_DIGIT_RE.sub("", text)
    if not digits:
        raise ValueError("no digits found")
    if digits.startswith("62"):
        normalized = digits
    elif digits.startswith("0"):
        normalized = "62" + digits[1:]
    elif digits.startswith("8"):
        normalized = "62" + digits
    else:
        raise ValueError("number must start with 62, 0, or 8")
    if not _MOBILE_RE.match(normalized):
        raise ValueError("not an Indonesian mobile number")
    return normalized


def _read_lines(path: str | Path) -> list[str]:
    file_path = Path(path)
    size = file_path.stat().st_size
    if size > MAX_FILE_BYTES:
        raise ValueError(f"file is too large ({size} bytes, max {MAX_FILE_BYTES})")
    text = file_path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if len(lines) > MAX_LINES:
        raise ValueError(f"file has too many lines (max {MAX_LINES})")
    for line_number, line in enumerate(lines, start=1):
        if len(line) > MAX_LINE_LENGTH:
            raise ValueError(f"line {line_number} is too long (max {MAX_LINE_LENGTH} chars)")
    return lines


def _is_header_row(cells: list[str]) -> bool:
    if not cells:
        return False
    first = cells[0].strip().lstrip("\ufeff").lower()
    return first in _HEADER_NAMES


def load_contacts(path: str | Path) -> ContactLoad:
    """Load recipient numbers from a CSV or plain text file.

    Invalid rows are collected with their line numbers instead of raising,
    so the caller can report every problem at once and abort before sending.
    Duplicate numbers (after normalization) keep their first occurrence.
    """
    lines = _read_lines(path)
    numbers: list[str] = []
    seen: set[str] = set()
    invalid: list[InvalidRow] = []
    duplicate_count = 0

    def add(raw: str, line_number: int) -> None:
        nonlocal duplicate_count
        try:
            normalized = normalize_number(raw)
        except ValueError as exc:
            invalid.append(InvalidRow(line=line_number, raw=raw.strip(), reason=str(exc)))
            return
        if normalized in seen:
            duplicate_count += 1
            return
        seen.add(normalized)
        numbers.append(normalized)

    first_content = next(
        (line for line in lines if line.strip() and not line.lstrip().startswith("#")),
        "",
    )
    first_cell = first_content.split(",", 1)[0]
    if "," in first_content or _is_header_row([first_cell]):
        reader = csv.reader(io.StringIO("\n".join(lines)))
        header_checked = False
        for line_number, row in enumerate(reader, start=1):
            if not row or not any(cell.strip() for cell in row):
                continue
            if row[0].lstrip().startswith("#"):
                continue
            if not header_checked:
                header_checked = True
                if _is_header_row(row):
                    continue
            add(row[0], line_number)
    else:
        for line_number, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            add(stripped.split(",")[0], line_number)

    if len(numbers) > MAX_NUMBERS:
        raise ValueError(f"too many valid numbers (max {MAX_NUMBERS})")
    return ContactLoad(numbers=numbers, invalid=invalid, duplicate_count=duplicate_count)


def load_blocklist(path: str | Path) -> ContactLoad:
    """Load an opt-out blocklist. Same file formats as contacts."""
    return load_contacts(path)


def file_size(path: str | Path) -> int:
    return os.path.getsize(path)
