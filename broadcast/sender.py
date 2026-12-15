"""Sequential campaign sender with budget-friendly pacing.

Messages are sent one by one, never in parallel, so the delay between
recipients stays predictable and the Fonnte account is not hammered. A
result is reported through the callback as soon as a recipient is done, so
the CLI can flush it to the log file before moving on. That makes a
campaign resumable after an interruption, which matters on mobile
connections and in Termux sessions.
"""

import random
import time
from typing import Callable

from .fonnte import FonnteClient
from .models import CampaignResult, SendResult

ResultCallback = Callable[[SendResult, int, int], None]
SleepFn = Callable[[float], None]
MessageFor = Callable[[str], str]


def mask_number(number: str) -> str:
    """Mask a normalized number for screen output, keeping first and last digits."""
    if len(number) >= 9:
        return f"{number[:5]}****{number[-4:]}"
    return "***"


def _send_with_retries(
    client: FonnteClient,
    number: str,
    message: str,
    max_attempts: int,
    retry_delay: float,
    sleep: SleepFn,
) -> SendResult:
    attempts = 0
    while True:
        attempts += 1
        outcome = client.send(number, message)
        if outcome.ok:
            return SendResult(number=number, status="OK", detail=outcome.detail, attempts=attempts)
        if not outcome.retryable or attempts >= max_attempts:
            return SendResult(
                number=number, status="GAGAL", detail=outcome.detail, attempts=attempts
            )
        sleep(retry_delay * attempts)


def run_campaign(
    numbers: list[str],
    message: str,
    client: FonnteClient,
    delay: float = 2.0,
    jitter: float = 0.0,
    max_attempts: int = 1,
    retry_delay: float = 5.0,
    sleep: SleepFn = time.sleep,
    rng: random.Random | None = None,
    on_result: ResultCallback | None = None,
    message_for: MessageFor | None = None,
) -> CampaignResult:
    """Send ``message`` (or ``message_for(number)``) to every number in order.

    KeyboardInterrupt stops the campaign cleanly: results collected so far
    are returned with ``interrupted=True`` instead of losing the run.
    """
    results: list[SendResult] = []
    total = len(numbers)
    rand = rng or random.Random()
    try:
        for index, number in enumerate(numbers, start=1):
            text = message_for(number) if message_for is not None else message
            result = _send_with_retries(
                client, number, text, max_attempts, retry_delay, sleep
            )
            results.append(result)
            if on_result is not None:
                on_result(result, index, total)
            if index < total:
                wait = delay + (rand.uniform(0, jitter) if jitter > 0 else 0.0)
                if wait > 0:
                    sleep(wait)
    except KeyboardInterrupt:
        return CampaignResult(results=results, interrupted=True)
    return CampaignResult(results=results)
