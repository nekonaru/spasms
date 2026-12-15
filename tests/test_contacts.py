import tempfile
import unittest
from pathlib import Path

from broadcast.contacts import (
    load_blocklist,
    load_contacts,
    load_contacts_files,
    normalize_number,
)


class NormalizeNumberTest(unittest.TestCase):
    def test_valid_forms(self):
        cases = {
            "081234567890": "6281234567890",
            "81234567890": "6281234567890",
            "+6281234567890": "6281234567890",
            "6281234567890": "6281234567890",
            " 0812-3456-7890 ": "6281234567890",
            "+62 812 3456 7890": "6281234567890",
            "0812.3456.7890": "6281234567890",
            "+62 (0)81234567890": "6281234567890",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(normalize_number(raw), expected)

    def test_international_numbers_only_with_flag(self):
        with self.assertRaises(ValueError):
            normalize_number("+447911123456")
        self.assertEqual(normalize_number("+447911123456", allow_intl=True), "447911123456")
        self.assertEqual(normalize_number("60123456789", allow_intl=True), "60123456789")
        self.assertEqual(normalize_number("+818012345678", allow_intl=True), "818012345678")
        self.assertEqual(normalize_number("081234567890", allow_intl=True), "6281234567890")
        for bad in ["12345", "+081234567890", "+9999999999999999999"]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    normalize_number(bad, allow_intl=True)

    def test_invalid_forms(self):
        cases = [
            "", "abc", "12345", "+442071234567", "62812", "0215551234", "08123",
            "telp081234567890", "81234567890.0", "081234567890 ext 9",
            "6280123456789", "081234567", "62 812 3456 7890 ext 9",
        ]
        for raw in cases:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    normalize_number(raw)


class LoadContactsTest(unittest.TestCase):
    def write_file(self, content: bytes) -> Path:
        tmp = tempfile.NamedTemporaryFile(
            mode="wb", suffix=".txt", delete=False, encoding=None
        )
        tmp.write(content)
        tmp.close()
        self.addCleanup(Path(tmp.name).unlink, missing_ok=True)
        return Path(tmp.name)

    def test_csv_with_header_and_extra_columns(self):
        path = self.write_file(b"nomor,nama\r\n081234567890,Ana\r\n085712345678,Budi\r\n")
        result = load_contacts(path)
        self.assertEqual(result.numbers, ["6281234567890", "6285712345678"])
        self.assertEqual(result.invalid, [])

    def test_csv_with_bom(self):
        path = self.write_file(b"\xef\xbb\xbfnomor,nama\n081234567890,Ana\n")
        result = load_contacts(path)
        self.assertEqual(result.numbers, ["6281234567890"])
        self.assertEqual(result.invalid, [])

    def test_txt_with_comments_and_blank_lines(self):
        path = self.write_file(b"# daftar\n\n081234567890\n# catatan\n085712345678\n")
        result = load_contacts(path)
        self.assertEqual(result.numbers, ["6281234567890", "6285712345678"])

    def test_duplicates_after_normalization(self):
        path = self.write_file("081234567890\n+6281234567890\n81234567890\n".encode())
        result = load_contacts(path)
        self.assertEqual(result.numbers, ["6281234567890"])
        self.assertEqual(result.duplicate_count, 2)

    def test_invalid_rows_report_line_numbers(self):
        path = self.write_file(b"nomor\n081234567890\nbukan-nomor\n123\n")
        result = load_contacts(path)
        self.assertEqual(result.numbers, ["6281234567890"])
        self.assertEqual([row.line for row in result.invalid], [3, 4])

    def test_csv_comment_before_header(self):
        path = self.write_file(b"# dummy numbers, replace before sending\nnomor,nama\n081234567890,Ana\n")
        result = load_contacts(path)
        self.assertEqual(result.numbers, ["6281234567890"])
        self.assertEqual(result.invalid, [])

    def test_txt_tab_annotation_uses_first_field(self):
        path = self.write_file("085712345678\tBudi9\n".encode())
        result = load_contacts(path)
        self.assertEqual(result.numbers, ["6285712345678"])
        self.assertEqual(result.invalid, [])

    def test_csv_number_column_can_follow_other_columns(self):
        path = self.write_file(b"nama,nomor\nAna,081234567890\n")
        result = load_contacts(path)
        self.assertEqual(result.numbers, ["6281234567890"])
        self.assertEqual(result.invalid, [])

    def test_semicolon_and_tab_delimited_files(self):
        semi = self.write_file(b"nomor;nama\n081234567890;Ana\n")
        tab = self.write_file(b"nomor\tnama\n081234567890\tAna\n")
        self.assertEqual(load_contacts(semi).numbers, ["6281234567890"])
        self.assertEqual(load_contacts(tab).numbers, ["6281234567890"])

    def test_embedded_newline_keeps_physical_line_numbers(self):
        path = self.write_file(b'nomor,nama\n081234567890,"Ana\nMaria"\nsalah\n')
        result = load_contacts(path)
        self.assertEqual(result.numbers, ["6281234567890"])
        self.assertEqual([row.line for row in result.invalid], [4])

    def test_length_boundaries(self):
        self.assertEqual(normalize_number("62812345678"), "62812345678")
        self.assertEqual(normalize_number("62812345678901"), "62812345678901")
        for bad in ["6281234567", "628123456789012"]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    normalize_number(bad)

    def test_too_many_lines_rejected(self):
        path = self.write_file(b"# komentar\n" * 20_001)
        with self.assertRaises(ValueError):
            load_contacts(path)

    def test_too_many_numbers_rejected(self):
        rows = "".join(f"08120000{index:04d}\n" for index in range(1, 10_002))
        path = self.write_file(rows.encode())
        with self.assertRaises(ValueError):
            load_contacts(path)

    def test_overlong_line_rejected(self):
        path = self.write_file(("0" * 4100 + "\n").encode())
        with self.assertRaises(ValueError):
            load_contacts(path)

    def test_merge_multiple_files_dedupes_across(self):
        first = self.write_file(b"nomor,nama\n081234567890,Ana\n")
        second = self.write_file(b"nomor,nama\n081234567890\n085712345678,Budi\n")
        result = load_contacts_files([str(first), str(second)])
        self.assertEqual(result.numbers, ["6281234567890", "6285712345678"])
        self.assertEqual(
            result.names, {"6281234567890": "Ana", "6285712345678": "Budi"}
        )
        self.assertEqual(result.duplicate_count, 1)

    def test_merge_reports_source_file_for_invalid_rows(self):
        good = self.write_file(b"081234567890\n")
        bad = self.write_file(b"081234567890\nsalah\n")
        result = load_contacts_files([str(good), str(bad)])
        self.assertEqual(len(result.invalid), 1)
        self.assertEqual(result.invalid[0].source, str(bad))
        self.assertEqual(result.invalid[0].line, 2)

    def test_separator_only_and_bare_intl_rejected(self):
        with self.assertRaises(ValueError):
            normalize_number("---")
        with self.assertRaises(ValueError):
            normalize_number("8123456", allow_intl=True)

    def test_oversized_file_rejected_before_reading(self):
        path = self.write_file(b"0" * (10 * 1024 * 1024 + 1))
        with self.assertRaises(ValueError) as caught:
            load_contacts(path)
        self.assertIn("too large", str(caught.exception))

    def test_load_blocklist_matches_contacts(self):
        path = self.write_file(b"081234567890\n")
        self.assertEqual(load_blocklist(path).numbers, ["6281234567890"])

    def test_missing_file_raises(self):
        with self.assertRaises(OSError):
            load_contacts("definitely-not-there-contacts.csv")


if __name__ == "__main__":
    unittest.main()
