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

    def test_any_ok_row_counts_as_completed(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        with CsvResultLog(tmp) as log:
            log.write(SendResult("6281234567890", "OK", "accepted", 1))
        with CsvResultLog(tmp, append=True) as log:
            log.write(SendResult("6281234567890", "GAGAL", "later failure", 1))
        self.assertEqual(load_completed_numbers(tmp), {"6281234567890"})

    def test_new_campaign_truncates_old_log(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        with CsvResultLog(tmp) as log:
            log.write(SendResult("6281234567890", "OK", "campaign A", 1))
        with CsvResultLog(tmp) as log:  # append=False: fresh campaign
            log.write(SendResult("6285712345678", "OK", "campaign B", 1))
        text = tmp.read_text(encoding="utf-8")
        self.assertNotIn("campaign A", text)
        self.assertEqual(text.count("number,status,detail,attempts"), 1)
        self.assertEqual(load_completed_numbers(tmp), {"6285712345678"})

    def test_append_repairs_missing_trailing_newline(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        tmp.write_text(
            "number,status,detail,attempts\n6281234567890,OK,accepted,1", encoding="utf-8"
        )
        with CsvResultLog(tmp, append=True) as log:
            log.write(SendResult("6285712345678", "OK", "accepted", 1))
        self.assertEqual(
            load_completed_numbers(tmp), {"6281234567890", "6285712345678"}
        )

    def test_formula_like_detail_is_neutralized(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        with CsvResultLog(tmp) as log:
            log.write(SendResult("6281234567890", "OK", "=2+5+cmd|' /C calc'!A0", 1))
        lines = tmp.read_text(encoding="utf-8").splitlines()
        self.assertIn("'=2+5", lines[1])

    def test_malformed_rows_are_ignored(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        tmp.write_text(
            "number,status,detail,attempts\n"
            "bukan-nomor,OK,x,1\n"
            "6281234567890,ENTAH,x,1\n"
            "6285712345678,OK,x,1\n",
            encoding="utf-8",
        )
        self.assertEqual(load_completed_numbers(tmp), {"6285712345678"})

    def test_missing_log_returns_empty(self):
        self.assertEqual(load_completed_numbers("definitely-missing-log.csv"), set())


if __name__ == "__main__":
    unittest.main()
