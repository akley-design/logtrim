# logtrim

Collapse repetitive log noise — consecutive duplicate lines, blank-line runs,
progress-bar spam — before it eats your context window, and see exactly how
much you saved in bytes, lines and estimated tokens.

Built for the everyday paste: build logs, test output and CI logs dropped into
LLM prompts, AI-agent sessions and chats, where the same warning repeated 500
times costs real tokens and buries the one line that matters.

- **AI agents & LLM context** — squeeze logs, test and build output before it
  goes into a prompt; repeats collapse to the first line plus `[×N]`, while
  errors and stack traces stay verbatim.
- **CI & local logs** — the same treatment for pipeline output and terminal
  scrollback, with the savings printed on every run.
- **Zero external dependencies** — Python >= 3.10 standard library only;
  `python -m logtrim --demo` works from a fresh clone, nothing to install.
- **Pipeline-friendly streams** — cleaned text only on `stdout`, the
  before/after report on `stderr` (human-readable, or `--json`).

<!-- Demo GIF placeholder: record a short terminal clip (10-15 s) running
     `python -m logtrim --demo`, save it as docs/assets/demo.gif, and the
     image below will pick it up. Show stdout collapsing and the stderr
     report line. -->
![logtrim demo (placeholder — add a terminal GIF at docs/assets/demo.gif)](docs/assets/demo.gif)

## Quickstart (30 seconds)

No install needed from the repo root — `--demo` runs a built-in dirty build
log generated in memory:

```bash
python -m logtrim --demo
```

Real input, three ways:

```bash
python -m logtrim path/to/build.log          # file argument
cat build.log | python -m logtrim            # stdin pipe
python -m logtrim build.log --json           # machine-readable report
```

Or install it as a command:

```bash
pip install .
logtrim --demo
```

Exit codes: `0` success, `1` input file unreadable, `2` no input given on a
terminal.

## Pipelines

Clean noisy output on its way somewhere useful — a file, a prompt, a CI
artifact:

```bash
# Test output -> a file you can paste into a prompt or attach to an issue
# (logtrim's own report still goes to your terminal, not the file)
pytest 2>&1 | python -m logtrim > clean-test-output.txt

# A CI log -> compact artifact
python -m logtrim ci.log > ci.clean.log

# Parse the savings: --json report lands on stderr, stdout stays clean text
python -m logtrim --json build.log > clean.log 2> metrics.json
python -c "import json; m = json.load(open('metrics.json')); print(m['saved_pct'], m['tokens_before_est'] - m['tokens_after_est'])"
```

## Example

Input (excerpt — 60 near-identical warnings in the full demo):

```
$ npm install logtrim-demo
Downloading packages [----------] 0% 0 KB/s
Downloading packages [#######---] 35% 315 KB/s
...
2026-12-09T10:00:00Z WARN deprecated: configure(opts_0) is deprecated, use configure_v2 instead (utils.py:120)
2026-12-09T10:00:01Z WARN deprecated: configure(opts_1) is deprecated, use configure_v2 instead (utils.py:121)
... (60 similar lines)
ERROR TypeError: Cannot read properties of undefined (reading 'config')
```

Output on stdout:

```
$ npm install logtrim-demo
Downloading packages [####################] 100% 900 KB/s
2026-12-09T10:00:00Z WARN deprecated: configure(opts_0) is deprecated, use configure_v2 instead (utils.py:120) [×60]
npm warn old lockfile: package-lock.json was generated for npm@8 [×40]
Compiling src/module.ts ...
ERROR TypeError: Cannot read properties of undefined (reading 'config') [×3]
    at loadConfig (src/config.ts:42:18)
    at main (src/main.ts:10:3)
Build failed: process exited with code 1
```

Report on stderr:

```
logtrim: 11890 -> 494 bytes (+95.8%) · lines 162 -> 10 · est. tokens 2973 -> 123 · 2.58 ms
```

With `--json` the same numbers arrive as one JSON object on stderr
(`bytes_before`, `bytes_after`, `lines_before`, `lines_after`,
`tokens_before_est`, `tokens_after_est`, `saved_pct`, `duration_ms`).
Timing varies per run; sizes are deterministic for a given input.

|                  | before | after | saved  |
|------------------|-------:|------:|-------:|
| bytes            |  11890 |   494 |  95.8% |
| lines            |    162 |    10 |  93.8% |
| est. tokens      |   2973 |   123 |  95.9% |

## Why this exists

Build logs, installers and test runners happily print the same warning
hundreds of times. When you paste that output into an issue, a chat, or an
LLM prompt, the repeats bury the one line that matters — and cost real
tokens. logtrim runs locally, touches nothing on the network, and shows its
work: every collapse keeps the first occurrence plus a `[×N]` count, and
the stderr report states the savings up front instead of asking for trust.

## How it works

1. ANSI escapes stripped; `\r\n`/`\r` normalized to `\n` (progress bars
   captured mid-update become ordinary lines).
2. Trailing whitespace trimmed per line; leading indentation untouched, so
   code and diffs keep their shape.
3. Runs of blank lines collapse to a single blank line; blank edges trimmed.
4. Exact consecutive duplicates collapse to the first line plus `[×N]`.
5. Warning lines (`warn`, `deprecat*`) additionally dedup after normalizing
   the key (leading timestamp dropped, digit runs and progress-bar runs
   replaced), so warnings that differ only by timestamp/line number collapse.
   Plain lines are **never** normalized-deduped: `x = 1` and `x = 2` in your
   code both survive.
6. Consecutive progress updates (percentages, KB/s-style throughput,
   downloading/compiling/building-style keywords) keep only the last line.
7. Lines containing `error`, `panic`, `exception`, `failed` or `fatal` are
   never dropped or normalized away; the first occurrence is kept verbatim.

## Limitations (honest list)

- **Token numbers are an estimate**: `tokens ≈ ceil(chars / 4)`, where
  `chars` is the text length in characters (not bytes). Real tokenizers vary
  by model and language; treat the delta as indicative, not exact.
- **Consecutive runs only.** A warning repeated later in the log, after other
  lines intervened, is kept again.
- **Normalized warning dedup is lossy by design.** Two warnings differing
  only in numbers (an id, a line number) merge into the first one plus
  `[×N]`; the individual variants are not recoverable from the output.
- **Progress detection is pattern-based** (percent, throughput, common
  English build keywords). Custom spinners or bars may pass through —
  though identical repeats still collapse via rule 4.
- Invalid UTF-8 bytes in the input are replaced with U+FFFD.
- Collapsing shows multiplicity, not each variant: no un-collapse mode.

## Development

```bash
python -m unittest discover -s tests -v   # 27 tests, zero dependencies
```

Architecture decisions live in
[`docs/adr/0001-python-stdlib-only.md`](docs/adr/0001-python-stdlib-only.md);
the original plan is
[`docs/plans/2026-12-09-logtrim.md`](docs/plans/2026-12-09-logtrim.md).

## License

MIT
