"""Core cleaning pipeline for logtrim.

Pure text-in/text-out: no I/O here, so every rule stays unit-testable.
Rules, in order:

1. Strip ANSI escapes; normalize ``\\r\\n``/``\\r`` to ``\\n``.
2. ``rstrip`` each line (leading indentation of code/diffs is preserved).
3. Collapse runs of blank lines to at most one; trim blank edges.
4. Exact consecutive duplicates -> first line + `` [×N]``.
5. Warning lines (``warn``/``deprecat``) also dedup on a normalized key
   (leading timestamp dropped, digit runs and progress-bar runs replaced).
   Plain lines never normalized-dedup, so code like ``x = 1`` / ``x = 2``
   survives untouched.
6. Consecutive progress lines keep only the last line of the run.
7. Important lines (``error``/``panic``/``exception``/``failed``/``fatal``)
   are never normalized-deduped or dropped; exact repeats keep the first
   occurrence verbatim plus `` [×N]``.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass

__all__ = ["Metrics", "clean", "process"]

_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\].*?(?:\x07|\x1b\\)")
_TS_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?\s*"
)
_DIGITS_RE = re.compile(r"\d+")
_BAR_RE = re.compile(r"[#=\->]+")
_PROGRESS_RE = re.compile(
    r"(\d+\s*%|\d+(?:[.,]\d+)?\s*(?:KB|MB|GB)/s|"
    r"downloading|installing|compiling|building|fetching|resolving|unpacking)",
    re.IGNORECASE,
)
_IMPORTANT_WORDS = ("error", "panic", "exception", "failed", "fatal")
_WARNING_WORDS = ("warn", "deprecat")


@dataclass(frozen=True)
class Metrics:
    bytes_before: int
    bytes_after: int
    lines_before: int
    lines_after: int
    tokens_before_est: int
    tokens_after_est: int
    saved_pct: float
    duration_ms: float

    def to_dict(self) -> dict:
        return {
            "bytes_before": self.bytes_before,
            "bytes_after": self.bytes_after,
            "lines_before": self.lines_before,
            "lines_after": self.lines_after,
            "tokens_before_est": self.tokens_before_est,
            "tokens_after_est": self.tokens_after_est,
            "saved_pct": self.saved_pct,
            "duration_ms": round(self.duration_ms, 3),
        }


def _normalized_key(line: str) -> str:
    s = _TS_RE.sub("", line.strip())
    s = _DIGITS_RE.sub("#", s)
    return _BAR_RE.sub("#", s)


def _kind_key(line: str) -> tuple[str, str]:
    if not line.strip():
        return "blank", ""
    lower = line.lower()
    if any(w in lower for w in _IMPORTANT_WORDS):
        return "important", line
    if _PROGRESS_RE.search(line):
        return "progress", _normalized_key(line)
    if any(w in lower for w in _WARNING_WORDS):
        return "warning", _normalized_key(line)
    return "plain", line


def clean(text: str) -> str:
    text = _ANSI_RE.sub("", text).replace("\r\n", "\n").replace("\r", "\n")

    # Entries: [kind, key, line, count]
    entries: list[list] = []
    for raw in text.split("\n"):
        line = raw.rstrip()
        kind, key = _kind_key(line)
        if entries and entries[-1][0] == kind and entries[-1][1] == key:
            entries[-1][3] += 1
            if kind == "progress":
                entries[-1][2] = line  # keep the final progress state
            continue
        entries.append([kind, key, line, 1])

    out: list[str] = []
    for kind, _key, line, count in entries:
        if kind == "blank":
            out.append("")
        elif kind == "progress":
            out.append(line)
        elif count > 1:
            out.append(f"{line} [×{count}]")
        else:
            out.append(line)

    while out and out[0] == "":
        out.pop(0)
    while out and out[-1] == "":
        out.pop()

    if not out:
        return ""
    return "\n".join(out) + "\n"


def _est_tokens(text: str) -> int:
    # Rough heuristic (~1 token per 4 chars), labeled "est." everywhere.
    return (len(text) + 3) // 4 if text else 0


def process(text: str, bytes_before: int) -> tuple[str, Metrics]:
    """Clean ``text`` and compute before/after metrics.

    ``bytes_before`` is the raw input size in bytes (may differ from
    re-encoding ``text`` when invalid bytes were replaced during decode).
    """
    start = time.perf_counter()
    cleaned = clean(text)
    duration_ms = (time.perf_counter() - start) * 1000.0

    bytes_after = len(cleaned.encode("utf-8"))
    saved_pct = (
        round(100.0 * (1.0 - bytes_after / bytes_before), 1) if bytes_before else 0.0
    )
    metrics = Metrics(
        bytes_before=bytes_before,
        bytes_after=bytes_after,
        lines_before=0 if not text else len(text.splitlines()),
        lines_after=0 if not cleaned else len(cleaned.splitlines()),
        tokens_before_est=_est_tokens(text),
        tokens_after_est=_est_tokens(cleaned),
        saved_pct=saved_pct,
        duration_ms=duration_ms,
    )
    return cleaned, metrics
