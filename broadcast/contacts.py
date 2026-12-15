"""Loading and normalization of recipient phone numbers.

Accepted input comes from a delimited file (comma, semicolon, or tab; a
``nomor``/``number``/``phone``/``target`` header cell in any column selects
that column, other columns are ignored) or a plain text file with one
number per line. Files may use UTF-8 with or without a BOM and LF or CRLF
line endings, so a file created on Windows also works in Termux. Letters
and annotations inside a number field are rejected, never merged into the
number, so a malformed row cannot silently become a different recipient.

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

_HEADER_NAMES = {
    "nomor", "number", "phone", "target", "no_hp", "nohp", "hp",
    "telepon", "telp", "no", "nomor_hp", "phone_number", "whatsapp", "wa", "mobile",
}
_MOBILE_RE = re.compile(r"^628[1-9]\d{7,10}$")
_NON_DIGIT_RE = re.compile(r"[^0-9]")
_SEPARATOR_CHARS = " -.()"


def normalize_number(raw: str, allow_intl: bool = False) -> str:
    """Normalize one phone number to digits without a leading plus sign.

    Indonesian numbers (``08...``, ``8...``, ``62...``, ``+62...``) become
    ``62...`` form and are validated as mobile numbers. With
    ``allow_intl=True``, other country codes are also accepted when they are
    written explicitly (with ``+`` or a non-Indonesian prefix).

    Raises ValueError with a short reason when the input is not plausible.
    """
    text = raw.strip()
    if not text:
        raise ValueError("empty number")
    text = re.sub(r"^(\+?62)\s*\(0\)", r"\1", text)
    had_plus = text.startswith("+")
    body = text[1:] if had_plus else text
    if any(not (ch.isdigit() or ch in _SEPARATOR_CHARS) for ch in body):
        raise ValueError("number contains letters or unexpected characters")
    compact = re.sub(r"\s+", "", body)
    if re.fullmatch(r"\d+\.0", compact):
        raise ValueError("number looks like a spreadsheet float, format it as text")
    digits = _NON_DIGIT_RE.sub("", body)
    if not digits:
        raise ValueError("no digits found")
    if had_plus and digits.startswith("0"):
        raise ValueError("after + the number must start with a country code, not 0")

    normalized = ""
    if digits.startswith("62"):
        normalized = digits
    elif digits.startswith("0"):
        normalized = "62" + digits[1:]
    elif digits.startswith("8") and not had_plus:
        normalized = "62" + digits
    if normalized and _MOBILE_RE.match(normalized):
        return normalized
    if not allow_intl:
        if normalized:
            raise ValueError("not an Indonesian mobile number")
        raise ValueError("number must start with 62, 0, or 8")
    if had_plus or not digits.startswith(("0", "8")):
        if 8 <= len(digits) <= 15:
            return digits
        raise ValueError("international number must have 8 to 15 digits")
    if normalized:
        raise ValueError("not an Indonesian mobile number")
    raise ValueError("number must start with a country code")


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


_NAME_HEADERS = {"nama", "name", "full_name", "fullname"}


def _header_column(cells: list[str]) -> int | None:
    for index, cell in enumerate(cells):
        if cell.strip().lstrip("\ufeff").lower() in _HEADER_NAMES:
            return index
    return None


def _name_column(cells: list[str]) -> int | None:
    for index, cell in enumerate(cells):
        if cell.strip().lstrip("\ufeff").lower() in _NAME_HEADERS:
            return index
    return None


def _detect_delimiter(line: str) -> str:
    best = ","
    best_count = 0
    for candidate in (",", ";", "\t"):
        count = line.count(candidate)
        if count > best_count:
            best = candidate
            best_count = count
    return best


def load_contacts(path: str | Path, allow_intl: bool = False) -> ContactLoad:
    """Load recipient numbers from a CSV or plain text file.

    Invalid rows are collected with their line numbers instead of raising,
    so the caller can report every problem at once and abort before sending.
    Duplicate numbers (after normalization) keep their first occurrence.
    """
    lines = _read_lines(path)
    numbers: list[str] = []
    names: dict[str, str] = {}
    seen: set[str] = set()
    invalid: list[InvalidRow] = []
    duplicate_count = 0

    def add(raw: str, line_number: int, name: str = "") -> None:
        nonlocal duplicate_count
        try:
            normalized = normalize_number(raw, allow_intl)
        except ValueError as exc:
            invalid.append(InvalidRow(line=line_number, raw=raw.strip(), reason=str(exc)))
            return
        if normalized in seen:
            duplicate_count += 1
            return
        seen.add(normalized)
        numbers.append(normalized)
        if name.strip():
            names[normalized] = name.strip()

    first_content = next(
        (line for line in lines if line.strip() and not line.lstrip().startswith("#")),
        "",
    )
    delimiter = _detect_delimiter(first_content)
    first_cells = first_content.split(delimiter)
    if delimiter in first_content or _header_column(first_cells) is not None:
        reader = csv.reader(io.StringIO("\n".join(lines)), delimiter=delimiter)
        header_checked = False
        number_column = 0
        name_column: int | None = None
        try:
            for row in reader:
                line_number = reader.line_num
                if not row or not any(cell.strip() for cell in row):
                    continue
                if row[0].lstrip().startswith("#"):
                    continue
                if not header_checked:
                    header_checked = True
                    column = _header_column(row)
                    if column is not None:
                        number_column = column
                        name_column = _name_column(row)
                        continue
                raw = row[number_column] if len(row) > number_column else ""
                name = (
                    row[name_column]
                    if name_column is not None and len(row) > name_column
                    else ""
                )
                add(raw, line_number, name)
        except csv.Error as exc:
            raise ValueError(f"CSV parse error: {exc}") from exc
    else:
        for line_number, line in enumerate(lines, start=1):
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            raw = stripped.split("\t")[0].split(";")[0].strip()
            add(raw, line_number)

    if len(numbers) > MAX_NUMBERS:
        raise ValueError(f"too many valid numbers (max {MAX_NUMBERS})")
    return ContactLoad(
        numbers=numbers, invalid=invalid, duplicate_count=duplicate_count, names=names
    )


def load_blocklist(path: str | Path, allow_intl: bool = False) -> ContactLoad:
    """Load an opt-out blocklist. Same file formats as contacts."""
    return load_contacts(path, allow_intl)


def load_contacts_files(paths: list[str], allow_intl: bool = False) -> ContactLoad:
    """Load and merge several contact (or blocklist) files in order.

    Numbers are deduplicated across files and names keep the first
    occurrence. Invalid rows carry their source file.
    """
    numbers: list[str] = []
    names: dict[str, str] = {}
    invalid: list[InvalidRow] = []
    seen: set[str] = set()
    duplicate_count = 0
    for path in paths:
        loaded = load_contacts(path, allow_intl)
        duplicate_count += loaded.duplicate_count
        for row in loaded.invalid:
            invalid.append(
                InvalidRow(line=row.line, raw=row.raw, reason=row.reason, source=str(path))
            )
        for number in loaded.numbers:
            if number in seen:
                duplicate_count += 1
                continue
            seen.add(number)
            numbers.append(number)
            if number in loaded.names:
                names[number] = loaded.names[number]
    if len(numbers) > MAX_NUMBERS:
        raise ValueError(f"too many valid numbers (max {MAX_NUMBERS})")
    return ContactLoad(
        numbers=numbers, invalid=invalid, duplicate_count=duplicate_count, names=names
    )


def file_size(path: str | Path) -> int:
    return os.path.getsize(path)
