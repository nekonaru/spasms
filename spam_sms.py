#!/usr/bin/env python3
"""Send WhatsApp messages through Fonnte (https://fonnte.com).

Two modes:

- Single number (the original mode): send a message to one number, repeated
  ``--count`` times with ``--delay`` seconds between sends. Use this for
  your own number or a number that agreed to receive messages.
- Contact list: send one message to every number in a CSV/TXT file. This
  mode requires ``--have-consent`` and supports an opt-out ``--blocklist``,
  a ``--dry-run`` preview, a CSV result log, and ``--resume``.

The Fonnte token is read from the environment variable ``FONTE_TOKEN``
(``FONNTE_TOKEN`` is accepted as an alias). It is never printed or logged.

Examples:
    export FONTE_TOKEN="your-api-token"
    python3 spam_sms.py -n 081234567890 -m "hello" -c 5 -d 3
    python3 spam_sms.py --contacts contacts.csv --dry-run -m "hello"
    python3 spam_sms.py --contacts contacts.csv --have-consent -m "hello" --log hasil.csv
"""

import argparse
import json
import os
import random
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, NoReturn

from broadcast import __version__
from broadcast.contacts import load_contacts_files, normalize_number
from broadcast.fonnte import FonnteClient
from broadcast.models import ContactLoad, InvalidRow
from broadcast.report import (
    CsvResultLog,
    build_report,
    load_completed_numbers,
    summarize_log,
)
from broadcast.scheduler import parse_window, seconds_until_window
from broadcast.sender import mask_number, run_campaign
from broadcast.templating import render_message
from broadcast.termux import TermuxError, fetch_termux_contacts

DEFAULT_MESSAGE = "Hello, this is an automatic message."
MAX_MESSAGE_CHARS = 10_000
MAX_VARIANTS = 100
_sleep = time.sleep

# Keys allowed in --config files. Consent, dry-run, resume, and the
# standalone actions are deliberately excluded: they are per-run decisions.
CONFIG_KEYS = {
    "contacts", "blocklist", "message", "message_file", "template", "intl",
    "delay", "jitter", "rate_limit", "window", "max_attempts", "retry_delay",
    "timeout", "log", "limit", "variant_mode",
}
CONFIG_DEFAULTS = {
    "delay": 2.0,
    "jitter": 0.0,
    "rate_limit": 0,
    "max_attempts": 1,
    "retry_delay": 5.0,
    "timeout": 15.0,
    "variant_mode": "round",
    "template": False,
    "intl": False,
}
EXIT_OK = 0
EXIT_ERROR = 1
EXIT_PARTIAL = 2
EXIT_INTERRUPTED = 130


def _load_token() -> str:
    for name in ("FONTE_TOKEN", "FONNTE_TOKEN"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


def _error(message: str) -> int:
    print(f"ERROR: {message}", file=sys.stderr)
    return EXIT_ERROR


def _print_invalid(label: str, invalid: list[InvalidRow]) -> None:
    for row in invalid:
        where = f"{row.source} line {row.line}" if row.source else f"line {row.line}"
        print(f"  {where}: {row.raw!r} ({row.reason})", file=sys.stderr)


class _Parser(argparse.ArgumentParser):
    """ArgumentParser whose usage errors exit 1, not 2 (2 means partial send)."""

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(EXIT_ERROR, f"{self.prog}: error: {message}\n")


def _validate_ranges(args: argparse.Namespace) -> str:
    checks = [
        ("--count", args.count, 1, 1000),
        ("--delay", args.delay, 0, 3600),
        ("--jitter", args.jitter, 0, 3600),
        ("--retry-delay", args.retry_delay, 0, 3600),
        ("--max-attempts", args.max_attempts, 1, 5),
        ("--timeout", args.timeout, 0.1, 120),
    ]
    for name, value, low, high in checks:
        if value is not None and not (low <= value <= high):
            return f"{name} must be between {low} and {high} (got {value})"
    if args.limit is not None and not (1 <= args.limit <= 10_000):
        return f"--limit must be between 1 and 10000 (got {args.limit})"
    for message in args.message or []:
        if not message.strip():
            return "--message must not be empty"
        if len(message) > MAX_MESSAGE_CHARS:
            return f"--message must be at most {MAX_MESSAGE_CHARS} characters"
    if not (0 <= args.rate_limit <= 600):
        return f"--rate-limit must be between 0 (off) and 600 (got {args.rate_limit})"
    if args.window:
        try:
            parse_window(args.window)
        except ValueError as exc:
            return f"--window: {exc}"
    return ""


def _load_config(path: str) -> tuple[dict, str]:
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        return {}, f"cannot read config {path!r}: {exc}"
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return {}, f"config {path!r} is not valid JSON: {exc}"
    if not isinstance(data, dict):
        return {}, f"config {path!r} must be a JSON object"
    unknown = sorted(set(data) - CONFIG_KEYS)
    if unknown:
        return {}, f"unknown config keys in {path!r}: {', '.join(unknown)}"
    return data, ""


def _apply_config(args: argparse.Namespace, data: dict) -> str:
    """Fill unset options from the config file. CLI flags always win."""
    for key, value in data.items():
        if getattr(args, key) is not None:
            continue
        if key in ("contacts", "blocklist", "message"):
            if isinstance(value, str):
                value = [value]
            if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
                return f"config key {key!r} must be a string or a list of strings"
        elif key in ("template", "intl"):
            if not isinstance(value, bool):
                return f"config key {key!r} must be true or false"
        elif key in ("delay", "jitter", "retry_delay", "timeout"):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return f"config key {key!r} must be a number"
            value = float(value)
        elif key in ("rate_limit", "max_attempts", "limit"):
            if isinstance(value, bool) or not isinstance(value, int):
                return f"config key {key!r} must be an integer"
        elif key == "variant_mode":
            if value not in ("round", "random"):
                return "config key 'variant_mode' must be 'round' or 'random'"
        elif key == "window":
            if not isinstance(value, str):
                return "config key 'window' must be a string like '09:00-17:00'"
        else:  # log, message_file
            if not isinstance(value, str):
                return f"config key {key!r} must be a string"
        setattr(args, key, value)
    return ""


def _with_defaults(args: argparse.Namespace) -> None:
    for key, default in CONFIG_DEFAULTS.items():
        if getattr(args, key) is None:
            setattr(args, key, default)


def _load_variants(args: argparse.Namespace) -> tuple[list[str], str]:
    """Collect message variants from repeated -m flags and --message-file."""
    variants = list(args.message or [])
    if args.message_file:
        try:
            text = Path(args.message_file).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            return [], f"cannot read message file {args.message_file!r}: {exc}"
        lines = [
            line.strip()
            for line in text.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        if not lines:
            return [], f"message file {args.message_file!r} has no message lines"
        variants.extend(lines)
    if len(variants) > MAX_VARIANTS:
        return [], f"too many message variants (max {MAX_VARIANTS})"
    for variant in variants:
        if len(variant) > MAX_MESSAGE_CHARS:
            return [], f"each message must be at most {MAX_MESSAGE_CHARS} characters"
    return variants, ""


def _variant_picker(variants: list[str], mode: str) -> Callable[[str], str]:
    if len(variants) == 1:
        fixed = variants[0]
        return lambda number: fixed
    if mode == "random":
        rng = random.Random()
        return lambda number: rng.choice(variants)
    counter = {"index": 0}

    def pick_round_robin(number: str) -> str:
        text = variants[counter["index"] % len(variants)]
        counter["index"] += 1
        return text

    return pick_round_robin


def _print_dry_run(numbers: list[str], notes: list[str], repeats: int = 1) -> int:
    for note in notes:
        print(note)
    print(f"Recipients: {len(numbers)}")
    shown = numbers[:50]
    for number in shown:
        print(f"  {mask_number(number)}")
    if len(numbers) > len(shown):
        print(f"  ... and {len(numbers) - len(shown)} more")
    if repeats > 1:
        print(f"Each recipient would receive {repeats} messages (single-number mode).")
    print("Dry run: nothing was sent and no token was required.")
    return EXIT_OK if numbers else EXIT_ERROR


def _make_window_waiter(window: tuple) -> Callable[[int], None]:
    def wait(index: int) -> None:
        seconds = seconds_until_window(datetime.now(), window)
        if seconds > 0:
            print(
                f"Outside the send window, waiting {int(seconds)} s until it opens...",
                file=sys.stderr,
            )
            _sleep(seconds)

    return wait


def _execute(
    numbers: list[str],
    message: str,
    args: argparse.Namespace,
    message_for: "Callable[[str], str] | None" = None,
) -> int:
    token = _load_token()
    if not token:
        return _error(
            "set the FONTE_TOKEN environment variable first "
            "(token from the Fonnte dashboard)"
        )
    client = FonnteClient(token, timeout=args.timeout)
    started_at = datetime.now()

    log: CsvResultLog | None = None
    if args.log:
        log_path = Path(args.log)
        if log_path.exists() and not args.resume and log_path.stat().st_size > 0:
            print(f"Warning: overwriting existing log file {log_path}", file=sys.stderr)
        try:
            log = CsvResultLog(log_path, append=args.resume)
        except OSError as exc:
            return _error(f"cannot open log file {log_path}: {exc}")

    def report(result, index, total):
        if log is not None:
            log.write(result)
        print(f"[{index}/{total}] {result.status} {mask_number(result.number)} -> {result.detail}")

    before_send = _make_window_waiter(parse_window(args.window)) if args.window else None
    try:
        campaign = run_campaign(
            numbers,
            message,
            client,
            delay=args.delay,
            jitter=args.jitter,
            max_attempts=args.max_attempts,
            retry_delay=args.retry_delay,
            on_result=report,
            message_for=message_for,
            rate_limit=args.rate_limit,
            before_send=before_send,
        )
    finally:
        if log is not None:
            log.close()

    print(
        f"\nDone: {campaign.success_count} succeeded, "
        f"{campaign.failure_count} failed, {len(campaign.results)} attempted."
    )
    if args.report:
        summary = build_report(campaign, started_at, datetime.now())
        try:
            Path(args.report).write_text(
                json.dumps(summary, indent=2) + "\n", encoding="utf-8"
            )
            print(f"Report written to {args.report}")
        except OSError as exc:
            print(f"Warning: could not write report {args.report}: {exc}", file=sys.stderr)
    if campaign.interrupted:
        print("Interrupted by user. Re-run with --resume to continue.", file=sys.stderr)
        return EXIT_INTERRUPTED
    if campaign.failure_count == 0 and campaign.success_count == len(numbers):
        return EXIT_OK
    return EXIT_PARTIAL


def _run_contacts_mode(args: argparse.Namespace) -> int:
    if args.count is not None:
        return _error("--count belongs to single-number mode and cannot be combined with --contacts")
    if args.message is None and args.message_file is None and not args.dry_run:
        return _error("--message is required in contact-list mode")
    if args.log:
        input_paths = {Path(path).resolve() for path in args.contacts + (args.blocklist or [])}
        if Path(args.log).resolve() in input_paths:
            return _error("--log must not point at a contacts or blocklist file")
    if args.resume and not Path(args.log).exists():
        return _error(f"--resume was given but log file does not exist: {args.log}")
    if not args.dry_run and not args.have_consent:
        return _error(
            "contact-list mode requires --have-consent: only send to numbers "
            "that agreed to receive your messages"
        )

    try:
        contacts: ContactLoad = load_contacts_files(args.contacts, args.intl)
    except (OSError, ValueError) as exc:
        return _error(f"cannot read contacts file(s) {args.contacts!r}: {exc}")
    if contacts.invalid:
        print(f"ERROR: contacts file has {len(contacts.invalid)} invalid rows:", file=sys.stderr)
        _print_invalid("contacts", contacts.invalid)
        return EXIT_ERROR

    blocked_count = 0
    numbers = list(contacts.numbers)
    if args.blocklist:
        try:
            blocklist = load_contacts_files(args.blocklist, args.intl)
        except (OSError, ValueError) as exc:
            return _error(f"cannot read blocklist file(s) {args.blocklist!r}: {exc}")
        if blocklist.invalid:
            print(
                f"ERROR: blocklist file has {len(blocklist.invalid)} invalid rows:",
                file=sys.stderr,
            )
            _print_invalid("blocklist", blocklist.invalid)
            return EXIT_ERROR
        blocked = set(blocklist.numbers)
        numbers = [number for number in numbers if number not in blocked]
        blocked_count = len(contacts.numbers) - len(numbers)

    resumed_count = 0
    if args.resume:
        try:
            completed = load_completed_numbers(args.log, args.intl)
        except (OSError, UnicodeDecodeError) as exc:
            return _error(f"cannot read log file {args.log}: {exc}")
        kept = [number for number in numbers if number not in completed]
        resumed_count = len(numbers) - len(kept)
        numbers = kept

    if args.limit is not None:
        numbers = numbers[: args.limit]

    variants, variant_error = _load_variants(args)
    if variant_error:
        return _error(variant_error)

    notes = []
    if contacts.duplicate_count:
        notes.append(f"Duplicates skipped: {contacts.duplicate_count}")
    if blocked_count:
        notes.append(f"Blocked (opt-out) skipped: {blocked_count}")
    if resumed_count:
        notes.append(f"Already completed in log, skipped: {resumed_count}")
    if len(variants) > 1:
        notes.append(f"Message variants: {len(variants)} ({args.variant_mode} pick).")

    picker = _variant_picker(variants or [""], args.variant_mode)
    message_for = picker if variants else None
    if args.template:
        if not variants and not args.dry_run:
            return _error("--template needs --message")
        template = variants[0] if variants else ""
        names = contacts.names
        base_picker = picker

        def message_for(number: str) -> str:  # noqa: F811
            return render_message(base_picker(number), number, names.get(number, ""))

        notes.append("Template enabled: {nama} and {nomor} are replaced per recipient.")
        if args.dry_run and numbers and variants:
            preview = render_message(template, mask_number(numbers[0]), names.get(numbers[0], ""))
            notes.append(f"Example message (number masked): {preview}")

    if args.dry_run:
        if not numbers:
            for note in notes:
                print(note)
            return _error("no recipients to send to")
        return _print_dry_run(numbers, notes)
    if not numbers:
        if resumed_count and not blocked_count and contacts.duplicate_count == 0:
            for note in notes:
                print(note)
            print("Nothing to do: every recipient is already completed in the log.")
            return EXIT_OK
        return _error("no recipients left after filtering (check duplicates, blocklist, and log)")
    for note in notes:
        print(note)
    return _execute(numbers, variants[0] if variants else "", args, message_for=message_for)


def _run_termux_export(args: argparse.Namespace) -> int:
    if args.contacts or args.number or args.have_consent or args.dry_run:
        return _error("--export-termux-contacts runs alone: do not combine it with sending options")
    try:
        result = fetch_termux_contacts()
    except TermuxError as exc:
        return _error(str(exc))
    csv_text = result.to_csv()
    if args.export_termux_contacts == "-":
        sys.stdout.write(csv_text)
    else:
        try:
            Path(args.export_termux_contacts).write_text(csv_text, encoding="utf-8")
        except OSError as exc:
            return _error(f"cannot write {args.export_termux_contacts}: {exc}")
        print(f"Exported {len(result.contacts)} contacts to {args.export_termux_contacts}")
    if result.invalid_count:
        print(f"Skipped invalid numbers: {result.invalid_count}", file=sys.stderr)
    if result.duplicate_count:
        print(f"Skipped duplicates: {result.duplicate_count}", file=sys.stderr)
    return EXIT_OK


def _run_status(args: argparse.Namespace) -> int:
    if args.contacts or args.number or args.have_consent or args.dry_run:
        return _error("--status runs alone: do not combine it with sending options")
    try:
        summary = summarize_log(args.status)
    except (OSError, UnicodeDecodeError) as exc:
        return _error(f"cannot read log file {args.status}: {exc}")
    if summary["rows"] == 0:
        return _error(f"no result rows found in {args.status}")
    print(f"Rows: {summary['rows']} ({summary['unique']} unique numbers)")
    print(f"Latest status per number: {summary['ok']} OK, {summary['failed']} failed")
    if summary["first_timestamp"]:
        print(f"Time span: {summary['first_timestamp']} to {summary['last_timestamp']}")
    for number, detail in summary["failures"][:10]:
        print(f"  GAGAL {mask_number(number)}: {detail}")
    if len(summary["failures"]) > 10:
        print(f"  ... and {len(summary['failures']) - 10} more failed")
    return EXIT_OK


def _run_single_mode(args: argparse.Namespace) -> int:
    if args.resume:
        return _error("--resume belongs to contact-list mode (--contacts)")
    if args.template:
        return _error("--template belongs to contact-list mode (--contacts)")
    try:
        number = normalize_number(args.number or "", args.intl)
    except ValueError as exc:
        return _error(f"invalid number: {exc}")

    if args.blocklist:
        try:
            blocklist = load_contacts_files(args.blocklist, args.intl)
        except (OSError, ValueError) as exc:
            return _error(f"cannot read blocklist file(s) {args.blocklist!r}: {exc}")
        if blocklist.invalid:
            print(
                f"ERROR: blocklist file has {len(blocklist.invalid)} invalid rows:",
                file=sys.stderr,
            )
            _print_invalid("blocklist", blocklist.invalid)
            return EXIT_ERROR
        if number in set(blocklist.numbers):
            return _error("number is on the blocklist (opt-out), refusing to send")

    variants, variant_error = _load_variants(args)
    if variant_error:
        return _error(variant_error)
    if not variants:
        variants = [DEFAULT_MESSAGE]
    repeats = args.count if args.count is not None else 10
    numbers = [number] * repeats
    notes = [f"Message variants: {len(variants)} ({args.variant_mode} pick)."] if len(variants) > 1 else []
    if args.dry_run:
        return _print_dry_run(numbers, notes, repeats=repeats)
    picker = _variant_picker(variants, args.variant_mode)
    return _execute(numbers, variants[0], args, message_for=picker)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="spam_sms.py",
        description=(
            "Send WhatsApp messages through Fonnte to one number or to a "
            "consenting contact list."
        ),
    )
    parser.add_argument("-n", "--number", "--nomor", dest="number",
                        help="Single recipient number, e.g. 081234567890")
    parser.add_argument("-m", "--message", dest="message", action="append",
                        help="Message text, repeatable for variants. Required in contact-list mode")
    parser.add_argument("--message-file", dest="message_file", metavar="FILE",
                        help="Read message variants from a file, one per line (# comments skipped)")
    parser.add_argument("--variant-mode", choices=("round", "random"), default=None,
                        help="How to pick among message variants (default: round)")
    parser.add_argument("-c", "--count", type=int, default=None,
                        help="Send repetitions in single-number mode (default: 10)")
    parser.add_argument("-d", "--delay", type=float, default=None,
                        help="Seconds between sends (default: 2)")
    parser.add_argument("--contacts", dest="contacts", metavar="FILE", action="append",
                        help="CSV or TXT contact list, one recipient per row (repeatable)")
    parser.add_argument("--blocklist", dest="blocklist", metavar="FILE", action="append",
                        help="CSV or TXT opt-out list to skip (repeatable)")
    parser.add_argument("--have-consent", action="store_true",
                        help="Confirm every contact agreed to receive messages (required to send)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview recipients without sending and without a token")
    parser.add_argument("--limit", type=int, default=None,
                        help="Only send to the first N recipients")
    parser.add_argument("--jitter", type=float, default=None,
                        help="Add up to this many random extra seconds between sends (default: 0)")
    parser.add_argument("--max-attempts", type=int, default=None,
                        help="Attempts per recipient for retryable failures (default: 1)")
    parser.add_argument("--retry-delay", type=float, default=None,
                        help="Base seconds between retry attempts (default: 5)")
    parser.add_argument("--timeout", type=float, default=None,
                        help="Network timeout per request in seconds (default: 15)")
    parser.add_argument("--log", dest="log", metavar="FILE",
                        help="Write one CSV result row per finished recipient")
    parser.add_argument("--resume", action="store_true",
                        help="Skip recipients already marked OK in the --log file")
    parser.add_argument("--template", action="store_true", default=None,
                        help="Replace {nama} and {nomor} per recipient in contact-list mode")
    parser.add_argument("--intl", action="store_true", default=None,
                        help="Also accept international numbers written with a country code")
    parser.add_argument("--report", metavar="FILE",
                        help="Write a masked JSON campaign summary to FILE")
    parser.add_argument("--status", metavar="FILE",
                        help="Summarize a result log file and exit")
    parser.add_argument("--rate-limit", type=int, default=None, metavar="N",
                        help="Send at most N messages per minute, 0 is off (default: 0)")
    parser.add_argument("--window", metavar="HH:MM-HH:MM",
                        help="Only send inside this daily window, wait outside it")
    parser.add_argument("--export-termux-contacts", nargs="?", const="-", metavar="FILE",
                        help="Export Android contacts from Termux as CSV to FILE (or stdout) and exit")
    parser.add_argument("--config", metavar="FILE",
                        help="JSON file with default options (CLI flags win, consent is never a config key)")
    parser.add_argument("--version", action="version", version=f"spasms {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.config:
        data, config_error = _load_config(args.config)
        if config_error:
            return _error(config_error)
        apply_error = _apply_config(args, data)
        if apply_error:
            return _error(apply_error)
    _with_defaults(args)

    range_error = _validate_ranges(args)
    if range_error:
        return _error(range_error)
    if args.export_termux_contacts is not None and args.status is not None:
        return _error("--export-termux-contacts and --status cannot be combined")
    if args.export_termux_contacts is not None:
        return _run_termux_export(args)
    if args.status is not None:
        return _run_status(args)
    if args.report and args.dry_run:
        return _error("--report needs a real send, it cannot be combined with --dry-run")
    if args.contacts and args.number:
        return _error("give either --number or --contacts, not both")
    if not args.contacts and not args.number:
        return _error("give --number for single-number mode or --contacts for a contact list")
    if args.resume and not args.log:
        return _error("--resume requires --log")
    if args.limit is not None and not args.contacts:
        return _error("--limit belongs to contact-list mode")

    if args.contacts:
        return _run_contacts_mode(args)
    return _run_single_mode(args)


if __name__ == "__main__":
    sys.exit(main())
