import unittest
from datetime import datetime, time

from broadcast.scheduler import (
    in_window,
    parse_hhmm,
    parse_window,
    seconds_until_window,
)


class ParseTest(unittest.TestCase):
    def test_parse_hhmm(self):
        self.assertEqual(parse_hhmm("09:00"), time(9, 0))
        self.assertEqual(parse_hhmm("9:05"), time(9, 5))
        self.assertEqual(parse_hhmm("23:59"), time(23, 59))

    def test_parse_hhmm_invalid(self):
        for bad in ["", "9", "24:00", "09:60", "abc", "09:0a"]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    parse_hhmm(bad)

    def test_parse_window(self):
        self.assertEqual(parse_window("09:00-17:00"), (time(9, 0), time(17, 0)))
        self.assertEqual(parse_window("22:00-06:00"), (time(22, 0), time(6, 0)))

    def test_parse_window_invalid(self):
        for bad in ["09:00", "09:00-09:00", "x-y"]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    parse_window(bad)


class WindowTest(unittest.TestCase):
    window = (time(9, 0), time(17, 0))
    overnight = (time(22, 0), time(6, 0))

    def test_in_window_regular(self):
        self.assertTrue(in_window(time(9, 0), self.window))
        self.assertTrue(in_window(time(12, 30), self.window))
        self.assertFalse(in_window(time(17, 0), self.window))
        self.assertFalse(in_window(time(8, 59), self.window))

    def test_in_window_overnight(self):
        self.assertTrue(in_window(time(23, 0), self.overnight))
        self.assertTrue(in_window(time(5, 59), self.overnight))
        self.assertFalse(in_window(time(12, 0), self.overnight))

    def test_seconds_until_window(self):
        inside = datetime(2026, 12, 15, 10, 0)
        before = datetime(2026, 12, 15, 8, 0)
        after = datetime(2026, 12, 15, 18, 0)
        self.assertEqual(seconds_until_window(inside, self.window), 0.0)
        self.assertEqual(seconds_until_window(before, self.window), 3600.0)
        self.assertEqual(seconds_until_window(after, self.window), 15 * 3600.0)

    def test_seconds_until_overnight_window(self):
        now = datetime(2026, 12, 15, 12, 0)
        self.assertEqual(seconds_until_window(now, self.overnight), 10 * 3600.0)


if __name__ == "__main__":
    unittest.main()
