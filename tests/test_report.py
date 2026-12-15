import tempfile
import unittest
from pathlib import Path

from broadcast.models import SendResult
from broadcast.report import CsvResultLog, load_completed_numbers


class ReportTest(unittest.TestCase):
    def test_write_and_load_completed(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        with CsvResultLog(tmp) as log:
            log.write(SendResult("6281234567890", "OK", "accepted", 1))
            log.write(SendResult("6285712345678", "GAGAL", "boom", 2))
        self.assertEqual(load_completed_numbers(tmp), {"6281234567890"})
        lines = tmp.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "number,status,detail,attempts")
        self.assertEqual(len(lines), 3)

    def test_latest_status_wins(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        with CsvResultLog(tmp) as log:
            log.write(SendResult("6281234567890", "OK", "accepted", 1))
        with CsvResultLog(tmp, append=True) as log:
            log.write(SendResult("6281234567890", "GAGAL", "later failure", 1))
        self.assertEqual(load_completed_numbers(tmp), set())

    def test_missing_log_returns_empty(self):
        self.assertEqual(load_completed_numbers("definitely-missing-log.csv"), set())


if __name__ == "__main__":
    unittest.main()
