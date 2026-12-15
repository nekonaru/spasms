import random
import unittest

from broadcast.fonnte import SendOutcome
from broadcast.sender import mask_number, run_campaign


class FakeClient:
    def __init__(self, script):
        self._script = list(script)
        self.calls = []

    def send(self, target, message):
        self.calls.append((target, message))
        item = self._script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


def ok(detail="accepted"):
    return SendOutcome(True, detail)


def fail(detail="no", retryable=False):
    return SendOutcome(False, detail, retryable=retryable)


class SenderTest(unittest.TestCase):
    def test_sends_in_order_with_delay_between(self):
        sleeps = []
        client = FakeClient([ok(), ok(), ok()])
        result = run_campaign(
            ["6281111111111", "6282222222222", "6283333333333"],
            "halo",
            client,
            delay=2,
            sleep=sleeps.append,
        )
        self.assertEqual(result.success_count, 3)
        self.assertFalse(result.interrupted)
        self.assertEqual(sleeps, [2, 2])
        self.assertEqual(
            [call[0] for call in client.calls],
            ["6281111111111", "6282222222222", "6283333333333"],
        )

    def test_retryable_failure_retried_until_success(self):
        sleeps = []
        client = FakeClient([fail("boom", retryable=True), ok()])
        result = run_campaign(
            ["6281111111111"],
            "halo",
            client,
            max_attempts=3,
            retry_delay=5,
            sleep=sleeps.append,
        )
        self.assertEqual(result.success_count, 1)
        self.assertEqual(result.results[0].attempts, 2)
        self.assertEqual(sleeps, [5])

    def test_non_retryable_failure_not_retried(self):
        client = FakeClient([fail("bad number"), ok()])
        result = run_campaign(
            ["6281111111111"], "halo", client, max_attempts=3, sleep=lambda _: None
        )
        self.assertEqual(result.failure_count, 1)
        self.assertEqual(len(client.calls), 1)

    def test_jitter_stays_within_bounds(self):
        sleeps = []
        client = FakeClient([ok(), ok(), ok(), ok()])
        run_campaign(
            ["6281111111111"] * 4,
            "halo",
            client,
            delay=1,
            jitter=3,
            sleep=sleeps.append,
            rng=random.Random(42),
        )
        self.assertEqual(len(sleeps), 3)
        for value in sleeps:
            self.assertGreaterEqual(value, 1)
            self.assertLessEqual(value, 4)

    def test_interrupt_returns_partial_results(self):
        client = FakeClient([ok(), KeyboardInterrupt()])
        seen = []
        result = run_campaign(
            ["6281111111111", "6282222222222", "6283333333333"],
            "halo",
            client,
            delay=0,
            sleep=lambda _: None,
            on_result=lambda r, i, total: seen.append(r.number),
        )
        self.assertTrue(result.interrupted)
        self.assertEqual(len(result.results), 1)
        self.assertEqual(seen, ["6281111111111"])

    def test_callback_receives_index_and_total(self):
        seen = []
        client = FakeClient([ok(), fail()])
        run_campaign(
            ["6281111111111", "6282222222222"],
            "halo",
            client,
            delay=0,
            sleep=lambda _: None,
            on_result=lambda r, i, total: seen.append((r.status, i, total)),
        )
        self.assertEqual(seen, [("OK", 1, 2), ("GAGAL", 2, 2)])

    def test_mask_number(self):
        self.assertEqual(mask_number("6281234567890"), "62812****7890")
        self.assertEqual(mask_number("123"), "***")


if __name__ == "__main__":
    unittest.main()
