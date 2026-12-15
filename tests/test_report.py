import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from broadcast.models import CampaignResult, SendResult
from broadcast.report import (
    CsvResultLog,
    build_report,
    load_completed_numbers,
    summarize_log,
)


class FixedClock:
    def __init__(self):
        self.moment = datetime(2026, 12, 15, 9, 30, 0)

    def __call__(self):
        current = self.moment
        self.moment = self.moment + timedelta(seconds=1)
        return current


class ReportTest(unittest.TestCase):
    def test_write_and_load_completed(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        with CsvResultLog(tmp) as log:
            log.write(SendResult("6281234567890", "OK", "accepted", 1))
            log.write(SendResult("6285712345678", "GAGAL", "boom", 2))
        self.assertEqual(load_completed_numbers(tmp), {"6281234567890"})
        lines = tmp.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "number,status,detail,attempts,timestamp")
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

    def test_timestamp_column_written(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        with CsvResultLog(tmp, clock=FixedClock()) as log:
            log.write(SendResult("6281234567890", "OK", "accepted", 1))
        lines = tmp.read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[0], "number,status,detail,attempts,timestamp")
        self.assertIn("2026-12-15T09:30:00", lines[1])

    def test_summarize_log(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        clock = FixedClock()
        with CsvResultLog(tmp, clock=clock) as log:
            log.write(SendResult("6281234567890", "OK", "accepted", 1))
            log.write(SendResult("6285712345678", "GAGAL", "boom", 2))
            log.write(SendResult("6285712345678", "OK", "retry worked", 3))
            log.write(SendResult("6287812345678", "GAGAL", "bad", 1))
        summary = summarize_log(tmp)
        self.assertEqual(summary["rows"], 4)
        self.assertEqual(summary["unique"], 3)
        self.assertEqual(summary["ok"], 2)
        self.assertEqual(summary["failed"], 1)
        self.assertEqual(summary["failures"][0][0], "6287812345678")
        self.assertLess(summary["first_timestamp"], summary["last_timestamp"])

    def test_build_report_masks_numbers(self):
        campaign = CampaignResult(
            results=[
                SendResult("6281234567890", "OK", "accepted", 1),
                SendResult("6285712345678", "GAGAL", "boom", 2),
            ]
        )
        start = datetime(2026, 12, 15, 9, 0, 0)
        end = datetime(2026, 12, 15, 9, 0, 30)
        report = build_report(campaign, start, end)
        self.assertEqual(report["attempted"], 2)
        self.assertEqual(report["ok"], 1)
        self.assertEqual(report["failed"], 1)
        self.assertEqual(report["duration_seconds"], 30.0)
        self.assertEqual(report["failures"][0]["number"], "62857****5678")
        self.assertNotIn("6285712345678", str(report))

    def test_log_permissions_restricted_on_posix(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        with mock.patch("broadcast.report.os.name", "posix"), mock.patch(
            "broadcast.report.os.chmod"
        ) as chmod:
            with CsvResultLog(tmp):
                pass
        chmod.assert_called_once()
        self.assertEqual(chmod.call_args.args[1], 0o600)
        self.assertEqual(chmod.call_args.args[0].name, tmp.name)

    def test_log_permissions_untouched_on_windows(self):
        tmp = Path(tempfile.mktemp(suffix=".csv"))
        self.addCleanup(tmp.unlink, missing_ok=True)
        with mock.patch("broadcast.report.os.chmod") as chmod:
            with CsvResultLog(tmp):
                pass
        if os.name != "posix":
            chmod.assert_not_called()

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
