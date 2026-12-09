import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def run_cli(args, input_bytes=b"", stdin_from_pipe=True):
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "PYTHONPATH": str(PROJECT_ROOT),
    }
    kw = {}
    if stdin_from_pipe:
        kw["input"] = input_bytes
    return subprocess.run(
        [sys.executable, "-m", "logtrim", *args],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        env=env,
        timeout=30,
        **kw,
    )


class TestDemo(unittest.TestCase):
    def test_demo_output_and_report(self):
        p = run_cli(["--demo"])
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        out = p.stdout.decode("utf-8")
        err = p.stderr.decode("utf-8")
        # Noise collapsed with counts; the real error preserved.
        self.assertIn("[×60]", out)
        self.assertIn("[×40]", out)
        self.assertIn("ERROR TypeError", out)
        self.assertIn("Build failed", out)
        self.assertEqual(out.count("Downloading packages"), 1)
        self.assertIn("100%", out)
        self.assertIn("bytes", err)
        self.assertIn("ms", err)

    def test_demo_json_report_on_stderr_only(self):
        p = run_cli(["--demo", "--json"])
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
        report = json.loads(p.stderr.decode("utf-8"))
        self.assertLess(report["bytes_after"], report["bytes_before"])
        self.assertLess(report["lines_after"], report["lines_before"])
        self.assertGreaterEqual(report["saved_pct"], 50.0)
        self.assertGreaterEqual(report["duration_ms"], 0.0)
        # stdout carries only cleaned text, never the report.
        self.assertNotIn("bytes_before", p.stdout.decode("utf-8"))


class TestInputs(unittest.TestCase):
    def test_stdin_pipe(self):
        p = run_cli([], input_bytes=b"warn dup\nwarn dup\nwarn dup\n")
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout.decode("utf-8"), "warn dup [×3]\n")
        self.assertIn("->", p.stderr.decode("utf-8"))

    def test_stdin_dash_explicit(self):
        p = run_cli(["-"], input_bytes=b"hello\n\n\nworld\n")
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout.decode("utf-8"), "hello\n\nworld\n")

    def test_file_argument(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "build.log"
            path.write_bytes(b"Compiling a.ts\nCompiling a.ts\nValueError: bad\n")
            p = run_cli([str(path)])
        self.assertEqual(p.returncode, 0)
        out = p.stdout.decode("utf-8")
        self.assertEqual(out.count("Compiling a.ts"), 1)
        self.assertIn("ValueError: bad", out)

    def test_empty_stdin(self):
        p = run_cli(["--json"], input_bytes=b"")
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stdout, b"")
        report = json.loads(p.stderr.decode("utf-8"))
        self.assertEqual(report["bytes_before"], 0)
        self.assertEqual(report["saved_pct"], 0.0)

    def test_missing_file(self):
        p = run_cli(["definitely-not-here-12345.log"])
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stdout, b"")
        self.assertIn("cannot read", p.stderr.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
