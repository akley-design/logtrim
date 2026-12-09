"""Built-in dirty-log sample for ``--demo``.

The sample is generated with loops so the source stays short while the
output looks like a real noisy build. It always goes through the same
``clean()`` pipeline as real input — no canned "after" output.
"""

from __future__ import annotations

__all__ = ["build_demo_text"]


def build_demo_text() -> str:
    lines: list[str] = ["$ npm install logtrim-demo"]

    # Progress bar with ANSI color and \r-free incremental updates (each
    # update is its own line here, as captured logs usually are).
    for pct in range(0, 101, 5):
        filled = pct // 5
        bar = "#" * filled + "-" * (20 - filled)
        lines.append(
            f"\x1b[36mDownloading packages [{bar}] {pct}% {pct * 9} KB/s\x1b[0m"
        )

    # The same deprecation warning 60 times, differing only in timestamp,
    # option suffix and source line number.
    for i in range(60):
        lines.append(
            f"2026-12-09T10:00:{i:02d}Z WARN deprecated: configure(opts_{i}) "
            f"is deprecated, use configure_v2 instead (utils.py:{120 + i})"
        )

    lines += ["", "", "", ""]

    # Exact duplicate warning, 40 times in a row.
    lines += ["npm warn old lockfile: package-lock.json was generated for npm@8"] * 40

    # Repeated build-step chatter (progress lines).
    lines += ["Compiling src/module.ts ..."] * 30

    # The real failure at the end: must survive verbatim (first copy).
    error = "ERROR TypeError: Cannot read properties of undefined (reading 'config')"
    lines += [
        error,
        error,
        error,
        "    at loadConfig (src/config.ts:42:18)",
        "    at main (src/main.ts:10:3)",
        "Build failed: process exited with code 1",
    ]

    return "\n".join(lines) + "\n"
