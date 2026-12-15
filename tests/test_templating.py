import unittest

from broadcast.templating import render_message


class TemplatingTest(unittest.TestCase):
    def test_replaces_name_and_number(self):
        text = render_message("Halo {nama}, pesan untuk {nomor}", "6281234567890", "Ana")
        self.assertEqual(text, "Halo Ana, pesan untuk 6281234567890")

    def test_missing_name_becomes_empty(self):
        self.assertEqual(render_message("Halo {nama}!", "6281234567890"), "Halo !")

    def test_unknown_placeholder_kept(self):
        self.assertEqual(render_message("Halo {kota}", "6281234567890"), "Halo {kota}")

    def test_single_pass_no_double_substitution(self):
        text = render_message("{nama}", "6281234567890", name="{nomor}")
        self.assertEqual(text, "{nomor}")

    def test_plain_message_unchanged(self):
        self.assertEqual(render_message("halo", "6281234567890"), "halo")


if __name__ == "__main__":
    unittest.main()
