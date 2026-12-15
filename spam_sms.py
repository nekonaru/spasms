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
import os
import sys
from pathlib import Path

from broadcast import __version__
from broadcast.contacts import load_blocklist, load_contacts, normalize_number
from broadcast.fonnte import FonnteClient
from broadcast.models import ContactLoad, InvalidRow
from broadcast.report import CsvResultLog, load_completed_numbers
from broadcast.sender import mask_number, run_campaign

DEFAULT_MESSAGE = "Hello, this is an automatic message."
MAX_MESSAGE_CHARS = 10_000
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
        print(f"  line {row.line}: {row.raw!r} ({row.reason})", file=sys.stderr)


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
    if args.message is not None:
        if not args.message.strip():
            return "--message must not be empty"
        if len(args.message) > MAX_MESSAGE_CHARS:
            return f"--message must be at most {MAX_MESSAGE_CHARS} characters"
    return ""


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


def _execute(numbers: list[str], message: str, args: argparse.Namespace) -> int:
    token = _load_token()
    if not token:
        return _error(
            "set the FONTE_TOKEN environment variable first "
            "(token from the Fonnte dashboard)"
        )
    client = FonnteClient(token, timeout=args.timeout)

    log: CsvResultLog | None = None
    if args.log:
        log_path = Path(args.log)
        if args.resume and not log_path.exists():
            return _error(f"--resume was given but log file does not exist: {log_path}")
        if log_path.exists() and not args.resume and log_path.stat().st_size > 0:
            print(f"Warning: overwriting existing log file {log_path}", file=sys.stderr)
        log = CsvResultLog(log_path, append=args.resume)

    def report(result, index, total):
        if log is not None:
            log.write(result)
        print(f"[{index}/{total}] {result.status} {mask_number(result.number)} -> {result.detail}")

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
        )
    finally:
        if log is not None:
            log.close()

    print(
        f"\nDone: {campaign.success_count} succeeded, "
        f"{campaign.failure_count} failed, {len(campaign.results)} attempted."
    )
    if campaign.interrupted:
        print("Interrupted by user. Re-run with --resume to continue.", file=sys.stderr)
        return EXIT_INTERRUPTED
    if campaign.failure_count == 0 and campaign.success_count == len(numbers):
        return EXIT_OK
    return EXIT_PARTIAL


def _run_contacts_mode(args: argparse.Namespace) -> int:
    if args.count is not None:
        return _error("--count belongs to single-number mode and cannot be combined with --contacts")
    if args.message is None:
        return _error("--message is required in contact-list mode")
    if not args.dry_run and not args.have_consent:
        return _error(
            "contact-list mode requires --have-consent: only send to numbers "
            "that agreed to receive your messages"
        )

    try:
        contacts: ContactLoad = load_contacts(args.contacts)
    except (OSError, ValueError) as exc:
        return _error(f"cannot read contacts file {args.contacts!r}: {exc}")
    if contacts.invalid:
        print(f"ERROR: contacts file has {len(contacts.invalid)} invalid rows:", file=sys.stderr)
        _print_invalid("contacts", contacts.invalid)
        return EXIT_ERROR

    blocked_count = 0
    numbers = list(contacts.numbers)
    if args.blocklist:
        try:
            blocklist = load_blocklist(args.blocklist)
        except (OSError, ValueError) as exc:
            return _error(f"cannot read blocklist file {args.blocklist!r}: {exc}")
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
        completed = load_completed_numbers(args.log)
        kept = [number for number in numbers if number not in completed]
        resumed_count = len(numbers) - len(kept)
        numbers = kept

    if args.limit is not None:
        numbers = numbers[: args.limit]

    notes = []
    if contacts.duplicate_count:
        notes.append(f"Duplicates skipped: {contacts.duplicate_count}")
    if blocked_count:
        notes.append(f"Blocked (opt-out) skipped: {blocked_count}")
    if resumed_count:
        notes.append(f"Already completed in log, skipped: {resumed_count}")

    if args.dry_run:
        return _print_dry_run(numbers, notes) if numbers else _error("no recipients to send to")
    if not numbers:
        return _error("no recipients left after filtering (check duplicates, blocklist, and log)")
    return _execute(numbers, args.message, args)


def _run_single_mode(args: argparse.Namespace) -> int:
    try:
        number = normalize_number(args.number or "")
    except ValueError as exc:
        return _error(f"invalid number: {exc}")

    if args.blocklist:
        try:
            blocklist = load_blocklist(args.blocklist)
        except (OSError, ValueError) as exc:
            return _error(f"cannot read blocklist file {args.blocklist!r}: {exc}")
        if blocklist.invalid:
            print(
                f"ERROR: blocklist file has {len(blocklist.invalid)} invalid rows:",
                file=sys.stderr,
            )
            _print_invalid("blocklist", blocklist.invalid)
            return EXIT_ERROR
        if number in set(blocklist.numbers):
            return _error("number is on the blocklist (opt-out), refusing to send")

    repeats = args.count if args.count is not None else 10
    numbers = [number] * repeats
    message = args.message if args.message is not None else DEFAULT_MESSAGE
    if args.dry_run:
        return _print_dry_run(numbers, [], repeats=repeats)
    return _execute(numbers, message, args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spam_sms.py",
        description=(
            "Send WhatsApp messages through Fonnte to one number or to a "
            "consenting contact list."
        ),
    )
    parser.add_argument("-n", "--number", "--nomor", dest="number",
                        help="Single recipient number, e.g. 081234567890")
    parser.add_argument("-m", "--message", dest="message",
                        help="Message text. Required in contact-list mode")
    parser.add_argument("-c", "--count", type=int, default=None,
                        help="Send repetitions in single-number mode (default: 10)")
    parser.add_argument("-d", "--delay", type=float, default=2.0,
                        help="Seconds between sends (default: 2)")
    parser.add_argument("--contacts", dest="contacts", metavar="FILE",
                        help="CSV or TXT contact list, one recipient per row")
    parser.add_argument("--blocklist", dest="blocklist", metavar="FILE",
                        help="CSV or TXT opt-out list to skip")
    parser.add_argument("--have-consent", action="store_true",
                        help="Confirm every contact agreed to receive messages (required to send)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Preview recipients without sending and without a token")
    parser.add_argument("--limit", type=int, default=None,
                        help="Only send to the first N recipients")
    parser.add_argument("--jitter", type=float, default=0.0,
                        help="Add up to this many random extra seconds between sends (default: 0)")
    parser.add_argument("--max-attempts", type=int, default=1,
                        help="Attempts per recipient for retryable failures (default: 1)")
    parser.add_argument("--retry-delay", type=float, default=5.0,
                        help="Base seconds between retry attempts (default: 5)")
    parser.add_argument("--timeout", type=float, default=15.0,
                        help="Network timeout per request in seconds (default: 15)")
    parser.add_argument("--log", dest="log", metavar="FILE",
                        help="Write one CSV result row per finished recipient")
    parser.add_argument("--resume", action="store_true",
                        help="Skip recipients already marked OK in the --log file")
    parser.add_argument("--version", action="version", version=f"spasms {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    range_error = _validate_ranges(args)
    if range_error:
        return _error(range_error)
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
