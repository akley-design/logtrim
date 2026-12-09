import unittest

from logtrim.clean import clean, process


class TestExactDuplicates(unittest.TestCase):
    def test_consecutive_duplicates_collapse_with_count(self):
        self.assertEqual(clean("a\na\na\nb\n"), "a [×3]\nb\n")

    def test_single_occurrence_has_no_marker(self):
        self.assertEqual(clean("a\nb\n"), "a\nb\n")

    def test_non_consecutive_duplicates_stay(self):
        self.assertEqual(clean("a\nb\na\n"), "a\nb\na\n")


class TestBlankLines(unittest.TestCase):
    def test_blank_runs_collapse_to_one(self):
        self.assertEqual(clean("a\n\n\n\nb\n"), "a\n\nb\n")

    def test_blank_edges_trimmed(self):
        self.assertEqual(clean("\n\na\n\n\n"), "a\n")

    def test_all_blank_is_empty(self):
        self.assertEqual(clean(""), "")
        self.assertEqual(clean("\n\n\n"), "")


class TestWhitespaceAndAnsi(unittest.TestCase):
    def test_trailing_ws_stripped_leading_kept(self):
        self.assertEqual(clean("    return x   \n"), "    return x\n")

    def test_ansi_escapes_stripped(self):
        self.assertEqual(clean("\x1b[31mERROR failed\x1b[0m\n"), "ERROR failed\n")

    def test_cr_line_endings_normalized(self):
        self.assertEqual(clean("one\r\ntwo\r\n"), "one\ntwo\n")


class TestWarningsAndProgress(unittest.TestCase):
    def test_warning_dedup_after_number_normalization(self):
        text = (
            "2026-12-09T10:00:00Z WARN deprecated call f(1) at a.py:10\n"
            "2026-12-09T10:00:01Z WARN deprecated call f(2) at a.py:20\n"
            "done\n"
        )
        out = clean(text)
        self.assertEqual(
            out,
            "2026-12-09T10:00:00Z WARN deprecated call f(1) at a.py:10 [×2]\n"
            "done\n",
        )

    def test_plain_lines_differing_only_by_numbers_not_merged(self):
        # Protects source code / diffs from the normalized dedup.
        self.assertEqual(clean("x = 1\nx = 2\n"), "x = 1\nx = 2\n")

    def test_progress_run_keeps_last(self):
        text = "downloading [##------] 25% 100 KB/s\ndownloading [######--] 75% 300 KB/s\n"
        self.assertEqual(clean(text), "downloading [######--] 75% 300 KB/s\n")

    def test_cr_progress_updates_keep_last(self):
        text = "downloading 10%\rdownloading 90%\n"
        self.assertEqual(clean(text), "downloading 90%\n")


class TestImportantLines(unittest.TestCase):
    def test_error_preserved_verbatim_with_count(self):
        err = "ERROR TypeError: boom"
        out = clean(f"{err}\n{err}\n{err}\n")
        self.assertEqual(out, f"{err} [×3]\n")

    def test_important_keywords_survive(self):
        text = "panic: runtime error\nBuild failed: exit code 1\nok\n"
        self.assertEqual(clean(text), text)

    def test_stack_frames_kept(self):
        text = "    at loadConfig (src/config.ts:42:18)\n    at main (src/main.ts:10:3)\n"
        self.assertEqual(clean(text), text)


class TestMetrics(unittest.TestCase):
    def test_concrete_numbers(self):
        cleaned, m = process("hello\nhello\nhello\n", 18)
        self.assertEqual(cleaned, "hello [×3]\n")
        self.assertEqual(m.bytes_before, 18)
        self.assertEqual(m.bytes_after, 12)  # × is 2 bytes in UTF-8
        self.assertEqual(m.lines_before, 3)
        self.assertEqual(m.lines_after, 1)
        self.assertEqual(m.tokens_before_est, 5)  # ceil(18/4)
        self.assertEqual(m.tokens_after_est, 3)  # ceil(11/4)
        self.assertEqual(m.saved_pct, 33.3)
        self.assertGreaterEqual(m.duration_ms, 0.0)

    def test_empty_input_no_division_by_zero(self):
        cleaned, m = process("", 0)
        self.assertEqual(cleaned, "")
        self.assertEqual(m.saved_pct, 0.0)
        self.assertEqual(m.bytes_before, 0)
        self.assertEqual(m.tokens_before_est, 0)

    def test_unicode_bytes_vs_chars(self):
        text = "héllo\n" * 5
        _cleaned, m = process(text, len(text.encode("utf-8")))
        self.assertEqual(m.bytes_before, 35)  # é is 2 bytes
        self.assertEqual(m.tokens_before_est, 8)  # ceil(30 chars / 4)

    def test_to_dict_keys(self):
        _cleaned, m = process("x\n", 2)
        self.assertEqual(
            set(m.to_dict()),
            {
                "bytes_before",
                "bytes_after",
                "lines_before",
                "lines_after",
                "tokens_before_est",
                "tokens_after_est",
                "saved_pct",
                "duration_ms",
            },
        )


if __name__ == "__main__":
    unittest.main()
