# 0001 — Python, stdlib only, flat package

## Decision

Implement logtrim in Python (>=3.10) using only the standard library, as a
flat `logtrim/` package importable from the project root
(`python -m logtrim --demo`), with tests via stdlib `unittest`.
`pyproject.toml` exposes an optional `logtrim` console script for installs.

## Why

The stated priority is a 30-second first run with visible metrics. A src
layout or a Rust toolchain would add install/build friction before the user
sees any benefit. The workload is pure text processing: interpreter startup
tens of milliseconds is invisible next to log sizes, and `unittest` needs
zero setup. Trade-off accepted: users need Python present (checked:
3.12.10 in this environment); distribution as a single binary is deferred.

## Consequences

- No dependency pinning, no lockfile, no CI matrix needed for v1.
- stdout/stderr are reconfigured to UTF-8 in the CLI so the `×N` marker and
  non-ASCII log content survive Windows consoles (cp1251).
- JSON metrics go to stderr (not stdout) to keep stdout a clean pipeline.
