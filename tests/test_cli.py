import contextlib
import csv
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import spam_sms
from broadcast.fonnte import SendOutcome


class FakeClient:
    script = []
    instances = []

    def __init__(self, token, timeout=15):
        self.token = token
        self.timeout = timeout
        self.calls = []
        FakeClient.instances.append(self)

    def send(self, target, message):
        self.calls.append((target, message))
        item = FakeClient.script.pop(0)
        if isinstance(item, BaseException):
            raise item
        return item


def ok():
    return SendOutcome(True, "accepted")


def fail():
    return SendOutcome(False, "boom")


class CliTest(unittest.TestCase):
    def setUp(self):
        FakeClient.script = []
        FakeClient.instances = []
        self.tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmpdir.cleanup)
        patcher = mock.patch.object(spam_sms, "FonnteClient", FakeClient)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write(self, name, content):
        path = Path(self.tmpdir.name) / name
        path.write_text(content, encoding="utf-8")
        return str(path)

    def run_main(self, argv, token="TESTTOKEN"):
        out = io.StringIO()
        err = io.StringIO()
        env = dict(os.environ)
        if token is None:
            env.pop("FONTE_TOKEN", None)
            env.pop("FONNTE_TOKEN", None)
        else:
            env["FONTE_TOKEN"] = token
        with mock.patch.dict(os.environ, env, clear=True):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = spam_sms.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_single_legacy_mode_repeats(self):
        FakeClient.script = [ok(), ok(), ok()]
        code, out, _ = self.run_main(["-n", "081234567890", "-m", "halo", "-c", "3", "-d", "0"])
        self.assertEqual(code, 0)
        self.assertEqual(len(FakeClient.instances), 1)
        calls = FakeClient.instances[0].calls
        self.assertEqual([c[0] for c in calls], ["6281234567890"] * 3)
        self.assertNotIn("6281234567890", out)  # masked on screen

    def test_single_dry_run_needs_no_token(self):
        code, out, _ = self.run_main(
            ["-n", "081234567890", "-c", "2", "--dry-run"], token=None
        )
        self.assertEqual(code, 0)
        self.assertEqual(FakeClient.instances, [])
        self.assertIn("Dry run", out)

    def test_contacts_dry_run_needs_no_token(self):
        contacts = self.write("c.csv", "nomor\n081234567890\n085712345678\n")
        code, out, _ = self.run_main(
            ["--contacts", contacts, "-m", "halo", "--dry-run"], token=None
        )
        self.assertEqual(code, 0)
        self.assertEqual(FakeClient.instances, [])
        self.assertIn("Recipients: 2", out)
        self.assertNotIn("6281234567890", out)

    def test_contacts_requires_consent(self):
        contacts = self.write("c.csv", "nomor\n081234567890\n")
        code, _, err = self.run_main(["--contacts", contacts, "-m", "halo", "-d", "0"])
        self.assertEqual(code, 1)
        self.assertIn("--have-consent", err)
        self.assertEqual(FakeClient.instances, [])

    def test_contacts_broadcast_partial_failure_exit_2_and_logs(self):
        contacts = self.write("c.csv", "nomor,nama\n081234567890,Ana\n085712345678,Budi\n")
        log = str(Path(self.tmpdir.name) / "hasil.csv")
        FakeClient.script = [ok(), fail()]
        code, out, _ = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "halo", "-d", "0", "--log", log]
        )
        self.assertEqual(code, 2)
        self.assertNotIn("6281234567890", out)
        with Path(log).open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual([r["status"] for r in rows], ["OK", "GAGAL"])
        self.assertEqual(rows[0]["number"], "6281234567890")

    def test_contacts_invalid_rows_abort_before_send(self):
        contacts = self.write("c.csv", "nomor\n081234567890\nsalah\n")
        code, _, err = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "halo", "-d", "0"]
        )
        self.assertEqual(code, 1)
        self.assertIn("line 3", err)
        self.assertEqual(FakeClient.instances, [])

    def test_blocklist_and_limit(self):
        contacts = self.write("c.txt", "081234567890\n085712345678\n087812345678\n")
        blocklist = self.write("block.txt", "085712345678\n")
        FakeClient.script = [ok(), ok()]
        code, _, _ = self.run_main(
            [
                "--contacts", contacts,
                "--blocklist", blocklist,
                "--have-consent", "-m", "halo", "-d", "0",
                "--limit", "2",
            ]
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            [call[0] for call in FakeClient.instances[0].calls],
            ["6281234567890", "6287812345678"],
        )

    def test_nomor_alias(self):
        FakeClient.script = [ok()]
        code, _, _ = self.run_main(["--nomor", "081234567890", "-c", "1", "-d", "0"])
        self.assertEqual(code, 0)
        self.assertEqual(FakeClient.instances[0].calls[0][0], "6281234567890")

    def test_fonnte_token_alias(self):
        FakeClient.script = [ok()]
        with mock.patch.dict(os.environ, {"FONNTE_TOKEN": "ALIAS"}, clear=True):
            with contextlib.redirect_stdout(io.StringIO()):
                code = spam_sms.main(["-n", "081234567890", "-c", "1", "-d", "0"])
        self.assertEqual(code, 0)
        self.assertEqual(FakeClient.instances[0].token, "ALIAS")

    def test_log_row_is_flushed_before_next_send(self):
        contacts = self.write("c.txt", "081234567890\n085712345678\n")
        log = Path(self.tmpdir.name) / "hasil.csv"
        observed = []
        original_send = FakeClient.send

        def peeking_send(client_self, target, message):
            if len(client_self.calls) == 1:
                observed.append("6281234567890" in log.read_text(encoding="utf-8"))
            return original_send(client_self, target, message)

        FakeClient.script = [ok(), ok()]
        with mock.patch.object(FakeClient, "send", peeking_send):
            code, _, _ = self.run_main(
                ["--contacts", contacts, "--have-consent", "-m", "h", "-d", "0",
                 "--log", str(log)]
            )
        self.assertEqual(code, 0)
        self.assertEqual(observed, [True])

    def test_dry_run_truncates_long_recipient_list(self):
        contacts = self.write("c.txt", "".join(f"08120000{index:04d}\n" for index in range(1, 52)))
        code, out, _ = self.run_main(["--contacts", contacts, "--dry-run"], token=None)
        self.assertEqual(code, 0)
        self.assertIn("Recipients: 51", out)
        self.assertIn("... and 1 more", out)

    def test_single_mode_blocklist_refuses(self):
        blocklist = self.write("block.txt", "081234567890\n")
        code, _, err = self.run_main(["-n", "081234567890", "--blocklist", blocklist])
        self.assertEqual(code, 1)
        self.assertIn("blocklist", err)
        self.assertEqual(FakeClient.instances, [])

    def test_misc_preflight_errors(self):
        contacts = self.write("c.txt", "081234567890\n")
        bad_block = self.write("bad_block.txt", "bukan-nomor\n")
        cases = [
            (["-n", "081234567890", "--limit", "2"], "--limit"),
            (["--contacts", contacts, "--resume"], "--resume"),
            (["--contacts", contacts, "--template", "--have-consent"], "required in contact-list mode"),
            (["--contacts", contacts, "--blocklist", bad_block, "--have-consent", "-m", "x"], "blocklist"),
            (["--contacts", "missing.csv", "--have-consent", "-m", "x"], "cannot read contacts"),
            (["-n", "081234567890", "-m", "x" * 10_001], "at most"),
            (["-n", "bukan-nomor"], "invalid number"),
            (["-n", "081234567890", "--count", "0"], "--count"),
        ]
        for argv, expected in cases:
            with self.subTest(argv=argv[:2]):
                code, _, err = self.run_main(argv)
                self.assertEqual(code, 1)
                self.assertIn(expected, err)
        self.assertEqual(FakeClient.instances, [])

    def test_resume_skips_completed(self):
        contacts = self.write("c.txt", "081234567890\n085712345678\n")
        log = self.write("hasil.csv", "number,status,detail,attempts\n6281234567890,OK,accepted,1\n")
        FakeClient.script = [ok()]
        code, _, _ = self.run_main(
            [
                "--contacts", contacts, "--have-consent", "-m", "halo",
                "-d", "0", "--log", log, "--resume",
            ]
        )
        self.assertEqual(code, 0)
        calls = FakeClient.instances[0].calls
        self.assertEqual([c[0] for c in calls], ["6285712345678"])

    def test_missing_token_blocks_send(self):
        contacts = self.write("c.txt", "081234567890\n")
        code, _, err = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "halo", "-d", "0"], token=None
        )
        self.assertEqual(code, 1)
        self.assertIn("FONTE_TOKEN", err)
        self.assertEqual(FakeClient.instances, [])

    def test_count_with_contacts_rejected(self):
        contacts = self.write("c.txt", "081234567890\n")
        code, _, err = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "halo", "-c", "3"]
        )
        self.assertEqual(code, 1)
        self.assertIn("--count", err)

    def test_both_modes_rejected_and_neither_rejected(self):
        contacts = self.write("c.txt", "081234567890\n")
        code1, _, _ = self.run_main(["-n", "081234567890", "--contacts", contacts, "-m", "x"])
        code2, _, _ = self.run_main(["-m", "x"])
        self.assertEqual((code1, code2), (1, 1))

    def test_invalid_range_rejected(self):
        code, _, err = self.run_main(["-n", "081234567890", "--delay=-1"])
        self.assertEqual(code, 1)
        self.assertIn("--delay", err)

    def test_argparse_error_exits_1_not_2(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                spam_sms.main(["--limit", "abc"])
        self.assertEqual(caught.exception.code, 1)

    def test_resume_with_nothing_left_exits_0(self):
        contacts = self.write("c.txt", "081234567890\n")
        log = self.write("hasil.csv", "number,status,detail,attempts\n6281234567890,OK,accepted,1\n")
        code, out, _ = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "halo",
             "-d", "0", "--log", log, "--resume"]
        )
        self.assertEqual(code, 0)
        self.assertIn("already completed", out)
        self.assertEqual(FakeClient.instances, [])

    def test_resume_missing_log_rejected_before_dry_run(self):
        contacts = self.write("c.txt", "081234567890\n")
        code, _, err = self.run_main(
            ["--contacts", contacts, "--dry-run", "--resume", "--log", "nope.csv"]
        )
        self.assertEqual(code, 1)
        self.assertIn("does not exist", err)

    def test_contacts_dry_run_without_message(self):
        contacts = self.write("c.txt", "081234567890\n")
        code, out, _ = self.run_main(["--contacts", contacts, "--dry-run"], token=None)
        self.assertEqual(code, 0)
        self.assertIn("Recipients: 1", out)

    def test_resume_in_single_mode_rejected(self):
        code, _, err = self.run_main(
            ["-n", "081234567890", "-c", "1", "--log", "x.csv", "--resume"]
        )
        self.assertEqual(code, 1)
        self.assertIn("--resume", err)

    def test_log_same_as_contacts_rejected(self):
        contacts = self.write("c.txt", "081234567890\n")
        code, _, err = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "halo", "--log", contacts]
        )
        self.assertEqual(code, 1)
        self.assertIn("--log", err)
        self.assertEqual(Path(contacts).read_text(encoding="utf-8"), "081234567890\n")

    def test_unreadable_log_directory_is_clean_error(self):
        contacts = self.write("c.txt", "081234567890\n")
        code, _, err = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "halo",
             "--log", self.tmpdir.name]
        )
        self.assertEqual(code, 1)
        self.assertIn("cannot open log file", err)

    def test_template_renders_per_recipient(self):
        contacts = self.write("c.csv", "nomor,nama\n081234567890,Ana\n085712345678,Budi\n")
        FakeClient.script = [ok(), ok()]
        code, _, _ = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "Halo {nama} ({nomor})",
             "-d", "0", "--template"]
        )
        self.assertEqual(code, 0)
        sent = [call[1] for call in FakeClient.instances[0].calls]
        self.assertEqual(sent, ["Halo Ana (6281234567890)", "Halo Budi (6285712345678)"])

    def test_without_template_braces_are_literal(self):
        contacts = self.write("c.csv", "nomor,nama\n081234567890,Ana\n")
        FakeClient.script = [ok()]
        self.run_main(["--contacts", contacts, "--have-consent", "-m", "Halo {nama}", "-d", "0"])
        self.assertEqual(FakeClient.instances[0].calls[0][1], "Halo {nama}")

    def test_template_rejected_in_single_mode(self):
        code, _, err = self.run_main(["-n", "081234567890", "-m", "halo", "--template"])
        self.assertEqual(code, 1)
        self.assertIn("--template", err)

    def test_termux_export_writes_csv(self):
        target = str(Path(self.tmpdir.name) / "kontak.csv")
        fake = SimpleNamespace(
            returncode=0,
            stdout='[{"name": "Ana", "number": "081234567890"}]',
            stderr="",
        )
        with mock.patch("broadcast.termux.subprocess.run", return_value=fake):
            code, out, _ = self.run_main(["--export-termux-contacts", target], token=None)
        self.assertEqual(code, 0)
        self.assertEqual(
            Path(target).read_text(encoding="utf-8").splitlines(),
            ["nomor,nama", "6281234567890,Ana"],
        )

    def test_termux_export_cannot_combine_with_send(self):
        contacts = self.write("c.txt", "081234567890\n")
        code, _, err = self.run_main(
            ["--export-termux-contacts", "--contacts", contacts]
        )
        self.assertEqual(code, 1)
        self.assertIn("runs alone", err)

    def test_intl_mode_accepts_foreign_number(self):
        contacts = self.write("c.txt", "+447911123456\n")
        code, _, _ = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "halo", "-d", "0"]
        )
        self.assertEqual(code, 1)
        FakeClient.script = [ok()]
        code, _, _ = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "halo", "-d", "0", "--intl"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(FakeClient.instances[0].calls[0][0], "447911123456")

    def test_multiple_contact_and_blocklist_files(self):
        first = self.write("a.txt", "081234567890\n")
        second = self.write("b.txt", "085712345678\n087812345678\n")
        blocked = self.write("block.txt", "087812345678\n")
        FakeClient.script = [ok(), ok()]
        code, _, _ = self.run_main(
            ["--contacts", first, "--contacts", second, "--blocklist", blocked,
             "--have-consent", "-m", "halo", "-d", "0"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            [call[0] for call in FakeClient.instances[0].calls],
            ["6281234567890", "6285712345678"],
        )

    def test_repeated_message_round_robin(self):
        FakeClient.script = [ok(), ok(), ok(), ok()]
        code, _, _ = self.run_main(["-n", "081234567890", "-m", "A", "-m", "B", "-c", "4", "-d", "0"])
        self.assertEqual(code, 0)
        self.assertEqual(
            [call[1] for call in FakeClient.instances[0].calls], ["A", "B", "A", "B"]
        )

    def test_message_file_with_comments(self):
        message_file = self.write("pesan.txt", "# komentar\nPagi\n\nSiang\n")
        FakeClient.script = [ok(), ok()]
        code, _, _ = self.run_main(
            ["-n", "081234567890", "--message-file", message_file, "-c", "2", "-d", "0"]
        )
        self.assertEqual(code, 0)
        self.assertEqual([call[1] for call in FakeClient.instances[0].calls], ["Pagi", "Siang"])

    def test_variant_random_uses_known_texts(self):
        FakeClient.script = [ok() for _ in range(5)]
        code, _, _ = self.run_main(
            ["-n", "081234567890", "-m", "A", "-m", "B", "-c", "5", "-d", "0",
             "--variant-mode", "random"]
        )
        self.assertEqual(code, 0)
        texts = [call[1] for call in FakeClient.instances[0].calls]
        self.assertEqual(len(texts), 5)
        self.assertTrue(set(texts) <= {"A", "B"})

    def test_unreadable_and_empty_message_file(self):
        empty = self.write("kosong.txt", "# hanya komentar\n")
        code1, _, err1 = self.run_main(["-n", "081234567890", "--message-file", "missing.txt"])
        code2, _, err2 = self.run_main(["-n", "081234567890", "--message-file", empty])
        self.assertEqual((code1, code2), (1, 1))
        self.assertIn("cannot read message file", err1)
        self.assertIn("no message lines", err2)

    def test_template_with_variants(self):
        contacts = self.write("c.csv", "nomor,nama\n081234567890,Ana\n085712345678,Budi\n")
        FakeClient.script = [ok(), ok()]
        code, _, _ = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "Halo {nama} 1",
             "-m", "Halo {nama} 2", "--template", "-d", "0"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            [call[1] for call in FakeClient.instances[0].calls],
            ["Halo Ana 1", "Halo Budi 2"],
        )

    def test_invalid_window_and_rate_limit_rejected(self):
        code1, _, err1 = self.run_main(["-n", "081234567890", "--window", "9-17"])
        code2, _, err2 = self.run_main(["-n", "081234567890", "--rate-limit", "9999"])
        self.assertEqual((code1, code2), (1, 1))
        self.assertIn("--window", err1)
        self.assertIn("--rate-limit", err2)

    def test_window_outside_sleeps_until_open(self):
        sleeps = []
        with mock.patch.object(spam_sms, "seconds_until_window", return_value=120.0), \
             mock.patch.object(spam_sms, "_sleep", sleeps.append):
            FakeClient.script = [ok()]
            code, _, err = self.run_main(
                ["-n", "081234567890", "-c", "1", "-d", "0", "--window", "09:00-17:00"]
            )
        self.assertEqual(code, 0)
        self.assertEqual(sleeps, [120.0])
        self.assertIn("Outside the send window", err)

    def test_rate_limit_stretches_gap_between_sends(self):
        with mock.patch("broadcast.sender.time.sleep") as sleeper:
            FakeClient.script = [ok(), ok()]
            code, _, _ = self.run_main(
                ["-n", "081234567890", "-c", "2", "-d", "0", "--rate-limit", "30"]
            )
        self.assertEqual(code, 0)
        sleeper.assert_called_once_with(2.0)

    def test_report_written_after_send(self):
        report = str(Path(self.tmpdir.name) / "laporan.json")
        FakeClient.script = [ok(), fail()]
        code, _, _ = self.run_main(
            ["-n", "081234567890", "-c", "2", "-d", "0", "--report", report]
        )
        self.assertEqual(code, 2)
        data = json.loads(Path(report).read_text(encoding="utf-8"))
        self.assertEqual((data["attempted"], data["ok"], data["failed"]), (2, 1, 1))
        self.assertNotIn("6281234567890", json.dumps(data))

    def test_report_rejected_with_dry_run(self):
        code, _, err = self.run_main(["-n", "081234567890", "--dry-run", "--report", "x.json"])
        self.assertEqual(code, 1)
        self.assertIn("--report", err)

    def test_status_summarizes_log(self):
        log = self.write(
            "hasil.csv",
            "number,status,detail,attempts,timestamp\n"
            "6281234567890,OK,accepted,1,2026-12-15T09:00:00\n"
            "6285712345678,GAGAL,boom,2,2026-12-15T09:01:00\n",
        )
        code, out, _ = self.run_main(["--status", log], token=None)
        self.assertEqual(code, 0)
        self.assertIn("Rows: 2 (2 unique numbers)", out)
        self.assertIn("1 OK, 1 failed", out)
        self.assertNotIn("6285712345678", out)

    def test_status_rejected_with_send_and_empty_log(self):
        contacts = self.write("c.txt", "081234567890\n")
        empty = self.write("kosong.csv", "number,status,detail,attempts,timestamp\n")
        code1, _, _ = self.run_main(["--status", empty, "--contacts", contacts], token=None)
        code2, _, err2 = self.run_main(["--status", empty], token=None)
        self.assertEqual((code1, code2), (1, 1))
        self.assertIn("no result rows", err2)

    def test_config_supplies_defaults(self):
        contacts = self.write("c.txt", "081234567890\n085712345678\n")
        config = self.write(
            "spasms.json",
            json.dumps({"contacts": contacts, "delay": 5, "message": ["Halo"]}),
        )
        with mock.patch("broadcast.sender.time.sleep") as sleeper:
            FakeClient.script = [ok(), ok()]
            code, _, _ = self.run_main(["--config", config, "--have-consent"])
        self.assertEqual(code, 0)
        sleeper.assert_called_once_with(5.0)
        self.assertEqual(len(FakeClient.instances[0].calls), 2)

    def test_cli_flags_override_config(self):
        contacts = self.write("c.txt", "081234567890\n085712345678\n")
        config = self.write("spasms.json", json.dumps({"delay": 99}))
        with mock.patch("broadcast.sender.time.sleep") as sleeper:
            FakeClient.script = [ok(), ok()]
            code, _, _ = self.run_main(
                ["--config", config, "--contacts", contacts, "--have-consent",
                 "-m", "Halo", "-d", "0"]
            )
        self.assertEqual(code, 0)
        sleeper.assert_not_called()

    def test_config_rejects_unknown_keys_and_consent(self):
        for payload in [{"have_consent": True}, {"delay": 1, "resume": True}]:
            with self.subTest(payload=payload):
                config = self.write("bad.json", json.dumps(payload))
                code, _, err = self.run_main(["--config", config, "-n", "081234567890"])
                self.assertEqual(code, 1)
                self.assertIn("unknown config keys", err)

    def test_config_rejects_bad_json_and_types(self):
        bad_json = self.write("broken.json", "{not json")
        bad_type = self.write("typed.json", json.dumps({"rate_limit": "many"}))
        code1, _, err1 = self.run_main(["--config", bad_json, "-n", "081234567890"])
        code2, _, err2 = self.run_main(["--config", bad_type, "-n", "081234567890"])
        self.assertEqual((code1, code2), (1, 1))
        self.assertIn("not valid JSON", err1)
        self.assertIn("must be an integer", err2)

    def test_log_overwrite_warning(self):
        log = self.write(
            "hasil.csv",
            "number,status,detail,attempts,timestamp\n6281234567890,OK,x,1,2026-12-15T09:00:00\n",
        )
        FakeClient.script = [ok()]
        code, _, err = self.run_main(["-n", "081234567890", "-c", "1", "-d", "0", "--log", log])
        self.assertEqual(code, 0)
        self.assertIn("overwriting existing log", err)

    def test_report_write_failure_is_a_warning(self):
        FakeClient.script = [ok()]
        code, _, err = self.run_main(
            ["-n", "081234567890", "-c", "1", "-d", "0", "--report", self.tmpdir.name]
        )
        self.assertEqual(code, 0)
        self.assertIn("could not write report", err)

    def test_contacts_blocklist_unreadable(self):
        contacts = self.write("c.txt", "081234567890\n")
        code, _, err = self.run_main(
            ["--contacts", contacts, "--blocklist", "missing.txt", "--have-consent", "-m", "x"]
        )
        self.assertEqual(code, 1)
        self.assertIn("cannot read blocklist", err)

    def test_resume_with_unreadable_log(self):
        contacts = self.write("c.txt", "081234567890\n")
        code, _, err = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "x",
             "--log", self.tmpdir.name, "--resume"]
        )
        self.assertEqual(code, 1)
        self.assertIn("cannot read log file", err)

    def test_contacts_variant_error(self):
        contacts = self.write("c.txt", "081234567890\n")
        code, _, err = self.run_main(
            ["--contacts", contacts, "--have-consent", "--message-file", "missing.txt"]
        )
        self.assertEqual(code, 1)
        self.assertIn("cannot read message file", err)

    def test_duplicates_note_and_template_preview(self):
        contacts = self.write("c.csv", "nomor,nama\n081234567890,Ana\n+6281234567890,Ana\n")
        code, out, _ = self.run_main(
            ["--contacts", contacts, "--dry-run", "-m", "Halo {nama}", "--template"]
        )
        self.assertEqual(code, 0)
        self.assertIn("Duplicates skipped: 1", out)
        self.assertIn("Example message (number masked): Halo Ana", out)

    def test_dry_run_all_blocked(self):
        contacts = self.write("c.txt", "081234567890\n")
        blocked = self.write("b.txt", "081234567890\n")
        code, out, err = self.run_main(["--contacts", contacts, "--blocklist", blocked, "--dry-run"])
        self.assertEqual(code, 1)
        self.assertIn("Blocked (opt-out) skipped: 1", out)
        self.assertIn("no recipients", err)

    def test_no_recipients_left_on_real_send(self):
        contacts = self.write("c.txt", "081234567890\n")
        blocked = self.write("b.txt", "081234567890\n")
        code, _, err = self.run_main(
            ["--contacts", contacts, "--blocklist", blocked, "--have-consent", "-m", "x"]
        )
        self.assertEqual(code, 1)
        self.assertIn("no recipients left", err)

    def test_termux_export_error_stdout_and_skips(self):
        with mock.patch(
            "broadcast.termux.subprocess.run", side_effect=FileNotFoundError("termux-contact-list")
        ):
            code, _, err = self.run_main(["--export-termux-contacts"], token=None)
        self.assertEqual(code, 1)
        self.assertIn("termux-api", err)

        fake = SimpleNamespace(
            returncode=0,
            stdout=(
                '[{"name":"Ana","number":"081234567890"},{"name":"X","number":"123"},'
                '{"name":"Ana2","number":"081234567890"}]'
            ),
            stderr="",
        )
        with mock.patch("broadcast.termux.subprocess.run", return_value=fake):
            code, out, err = self.run_main(["--export-termux-contacts"], token=None)
        self.assertEqual(code, 0)
        self.assertIn("nomor,nama", out)
        self.assertIn("Skipped invalid numbers: 1", err)
        self.assertIn("Skipped duplicates: 1", err)

        with mock.patch("broadcast.termux.subprocess.run", return_value=fake):
            code, _, err = self.run_main(["--export-termux-contacts", self.tmpdir.name], token=None)
        self.assertEqual(code, 1)
        self.assertIn("cannot write", err)

    def test_status_unreadable_and_many_failures(self):
        code, _, err = self.run_main(["--status", "missing.csv"], token=None)
        self.assertEqual(code, 1)
        self.assertIn("cannot read log file", err)
        rows = ["number,status,detail,attempts,timestamp"]
        for index in range(12):
            rows.append(f"62812000000{index:02d},GAGAL,boom,1,2026-12-15T09:00:00")
        log = self.write("banyak.csv", "\n".join(rows) + "\n")
        code, out, _ = self.run_main(["--status", log], token=None)
        self.assertEqual(code, 0)
        self.assertIn("... and 2 more failed", out)

    def test_single_blocklist_unreadable_and_invalid(self):
        code1, _, err1 = self.run_main(["-n", "081234567890", "--blocklist", "missing.txt"])
        bad = self.write("bad.txt", "bukan-nomor\n")
        code2, _, err2 = self.run_main(["-n", "081234567890", "--blocklist", bad])
        self.assertEqual((code1, code2), (1, 1))
        self.assertIn("cannot read blocklist", err1)
        self.assertIn("invalid rows", err2)

    def test_export_and_status_cannot_combine(self):
        log = self.write(
            "hasil.csv",
            "number,status,detail,attempts,timestamp\n6281234567890,OK,x,1,2026-12-15T09:00:00\n",
        )
        code, _, err = self.run_main(["--export-termux-contacts", "--status", log], token=None)
        self.assertEqual(code, 1)
        self.assertIn("cannot be combined", err)

    def test_all_failures_exit_2(self):
        FakeClient.script = [fail(), fail()]
        code, _, _ = self.run_main(["-n", "081234567890", "-c", "2", "-d", "0"])
        self.assertEqual(code, 2)

    def test_interrupt_exit_130_and_log_flushed(self):
        contacts = self.write("c.txt", "081234567890\n085712345678\n087812345678\n")
        log = str(Path(self.tmpdir.name) / "hasil.csv")
        FakeClient.script = [ok(), KeyboardInterrupt()]
        code, _, _ = self.run_main(
            ["--contacts", contacts, "--have-consent", "-m", "halo", "-d", "0", "--log", log]
        )
        self.assertEqual(code, 130)
        with Path(log).open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 1)


if __name__ == "__main__":
    unittest.main()
