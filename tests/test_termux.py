import subprocess
import unittest
from types import SimpleNamespace

from broadcast.termux import TermuxError, fetch_termux_contacts, parse_termux_contacts

SAMPLE = """
[
  {"name": "Ana", "number": "081234567890"},
  {"name": "Budi", "number": "+62 857-1234-5678"},
  {"name": "Ana lagi", "number": "6281234567890"},
  {"name": "Kantor", "number": "021-555-1234"},
  {"name": "Tanpa Nomor"}
]
"""


class ParseTermuxContactsTest(unittest.TestCase):
    def test_parse_filters_normalizes_and_dedupes(self):
        result = parse_termux_contacts(SAMPLE)
        self.assertEqual(
            [(c.number, c.name) for c in result.contacts],
            [("6281234567890", "Ana"), ("6285712345678", "Budi")],
        )
        self.assertEqual(result.invalid_count, 2)
        self.assertEqual(result.duplicate_count, 1)

    def test_csv_output_has_header_and_rows(self):
        text = parse_termux_contacts(SAMPLE).to_csv()
        self.assertEqual(
            text.splitlines(),
            ["nomor,nama", "6281234567890,Ana", "6285712345678,Budi"],
        )

    def test_bad_json_rejected(self):
        with self.assertRaises(TermuxError):
            parse_termux_contacts("not json")

    def test_non_list_rejected(self):
        with self.assertRaises(TermuxError):
            parse_termux_contacts('{"name": "Ana"}')


class FetchTermuxContactsTest(unittest.TestCase):
    def test_runs_command_and_parses(self):
        calls = []

        def runner(command, **kwargs):
            calls.append(command)
            return SimpleNamespace(returncode=0, stdout=SAMPLE, stderr="")

        result = fetch_termux_contacts(runner=runner)
        self.assertEqual(calls, [["termux-contact-list"]])
        self.assertEqual(len(result.contacts), 2)

    def test_missing_command_is_clear_error(self):
        def runner(command, **kwargs):
            raise FileNotFoundError(command[0])

        with self.assertRaises(TermuxError) as caught:
            fetch_termux_contacts(runner=runner)
        self.assertIn("termux-api", str(caught.exception))

    def test_timeout_is_clear_error(self):
        def runner(command, **kwargs):
            raise subprocess.TimeoutExpired(command, 30)

        with self.assertRaises(TermuxError):
            fetch_termux_contacts(runner=runner)

    def test_nonzero_exit_is_error(self):
        def runner(command, **kwargs):
            return SimpleNamespace(returncode=1, stdout="", stderr="permission denied")

        with self.assertRaises(TermuxError) as caught:
            fetch_termux_contacts(runner=runner)
        self.assertIn("permission denied", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
