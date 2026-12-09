"""logtrim CLI: cleaned text to stdout, before/after report to stderr."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .clean import Metrics, process
from .demo import build_demo_text

__all__ = ["main"]


def _configure_streams() -> None:
    # Keep the ×N marker and non-ASCII log content intact on Windows
    # consoles that default to cp1251/cp866.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def _human_report(m: Metrics) -> str:
    return (
        f"logtrim: {m.bytes_before} -> {m.bytes_after} bytes ({m.saved_pct:+.1f}%) · "
        f"lines {m.lines_before} -> {m.lines_after} · "
        f"est. tokens {m.tokens_before_est} -> {m.tokens_after_est} · "
        f"{m.duration_ms:.2f} ms"
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="logtrim",
        description=(
            "Collapse repetitive log noise (consecutive duplicates, blank "
            "runs, progress bars) and report before/after size."
        ),
    )
    parser.add_argument(
        "file",
        nargs="?",
        metavar="FILE",
        help="input file; omit or pass - to read stdin",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="run the built-in dirty-log sample instead of reading input",
    )
    parser.add_argument(
        "--json",
        dest="json_report",
        action="store_true",
        help="emit the metrics report as JSON (still on stderr)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    _configure_streams()

    if args.demo:
        raw = build_demo_text().encode("utf-8")
    elif args.file and args.file != "-":
        try:
            raw = Path(args.file).read_bytes()
        except OSError as exc:
            print(
                f"logtrim: error: cannot read '{args.file}': {exc.strerror or exc}",
                file=sys.stderr,
            )
            return 1
    else:
        if args.file is None and sys.stdin.isatty():
            parser.print_help(sys.stderr)
            print(
                "logtrim: error: pass a file argument or pipe input on stdin "
                "(try --demo for a quick taste)",
                file=sys.stderr,
            )
            return 2
        raw = sys.stdin.buffer.read()

    text = raw.decode("utf-8", errors="replace")
    cleaned, metrics = process(text, len(raw))

    try:
        # Write bytes directly: text-mode stdout on Windows would translate
        # \n to \r\n and the emitted bytes would diverge from the metrics.
        buffer = getattr(sys.stdout, "buffer", None)
        if buffer is not None:
            buffer.write(cleaned.encode("utf-8"))
            buffer.flush()
        else:
            sys.stdout.write(cleaned)
            sys.stdout.flush()
    except BrokenPipeError:
        # Downstream closed the pipe (e.g. `| head`): exit quietly.
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
        except (OSError, AttributeError, ValueError):
            pass
        return 0

    if args.json_report:
        print(json.dumps(metrics.to_dict()), file=sys.stderr)
    else:
        print(_human_report(metrics), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
