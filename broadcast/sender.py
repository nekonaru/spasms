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
BeforeSend = Callable[[int], None]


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
        sleep(outcome.retry_after if outcome.retry_after is not None else retry_delay * attempts)


def run_campaign(
    numbers: list[str],
    message: str,
    client: FonnteClient,
    delay: float = 2.0,
    jitter: float = 0.0,
    max_attempts: int = 1,
    retry_delay: float = 5.0,
    sleep: SleepFn | None = None,
    rng: random.Random | None = None,
    on_result: ResultCallback | None = None,
    message_for: MessageFor | None = None,
    rate_limit: int = 0,
    before_send: BeforeSend | None = None,
) -> CampaignResult:
    """Send ``message`` (or ``message_for(number)``) to every number in order.

    ``rate_limit`` caps sends per minute by stretching the gap between
    recipients. ``before_send(index)`` runs before each send, for example to
    wait for a send window to open. KeyboardInterrupt stops the campaign
    cleanly: results collected so far are returned with ``interrupted=True``
    instead of losing the run.
    """
    sleep_fn = sleep if sleep is not None else time.sleep
    results: list[SendResult] = []
    total = len(numbers)
    rand = rng or random.Random()
    min_gap = 60.0 / rate_limit if rate_limit > 0 else 0.0
    try:
        for index, number in enumerate(numbers, start=1):
            if before_send is not None:
                before_send(index)
            text = message_for(number) if message_for is not None else message
            result = _send_with_retries(
                client, number, text, max_attempts, retry_delay, sleep_fn
            )
            results.append(result)
            if on_result is not None:
                on_result(result, index, total)
            if index < total:
                wait = delay + (rand.uniform(0, jitter) if jitter > 0 else 0.0)
                wait = max(wait, min_gap)
                if wait > 0:
                    sleep_fn(wait)
    except KeyboardInterrupt:
        return CampaignResult(results=results, interrupted=True)
    return CampaignResult(results=results)
