"""Pure helpers for send windows like ``09:00-17:00``.

A window limits when messages go out, for example business hours only.
Windows that cross midnight (``22:00-06:00``) are supported. Everything
here is pure and takes the current datetime as an argument, so it is
testable without sleeping.
"""

import re
from datetime import datetime, time, timedelta

_HHMM_RE = re.compile(r"^(\d{1,2}):(\d{2})$")


def parse_hhmm(value: str) -> time:
    match = _HHMM_RE.match(value.strip())
    if not match:
        raise ValueError(f"invalid time {value!r}, use HH:MM")
    hour, minute = int(match.group(1)), int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"invalid time {value!r}, use HH:MM")
    return time(hour, minute)


def parse_window(value: str) -> tuple[time, time]:
    if "-" not in value:
        raise ValueError(f"invalid window {value!r}, use HH:MM-HH:MM")
    start_text, end_text = value.split("-", 1)
    start, end = parse_hhmm(start_text), parse_hhmm(end_text)
    if start == end:
        raise ValueError("window start and end must differ")
    return start, end


def in_window(now: time, window: tuple[time, time]) -> bool:
    start, end = window
    if start < end:
        return start <= now < end
    return now >= start or now < end


def seconds_until_window(now: datetime, window: tuple[time, time]) -> float:
    """Return 0 when inside the window, else seconds until it next opens."""
    if in_window(now.time(), window):
        return 0.0
    start, _ = window
    candidate = now.replace(hour=start.hour, minute=start.minute, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    return (candidate - now).total_seconds()
