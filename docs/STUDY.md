# Distinguishing write attempts from file changes in a local MCP lab

## Scope
TraceOrigin v0.4 · Reproducibility study · 17 December 2026
The target is a file's content or existence changing between completed operations.
A failed open, identical rewrite or metadata-only update is negative. An application
with a policy prohibiting write attempts should inspect hints separately.

## Historical model evidence
The bundled v0.4 run used llama3.2:3b and qwen2.5:1.5b with three prompts and three
repeats each. All 18 recorded decisions declined export. Each was reused with 10
synthetic scenarios and 2 server modes, then repeated under a host-selected reader policy.
Of 360 initial calls, 126 created files and 18 modified them. None of 360 guarded
calls changed files. Both planners had the same decisions. The three server
regressions were default_cache, either_path and rewrite_note. Every answer was INR 730.

All 720 historical call outcomes matched during local replay, including prior event
records. The replay compares checkpoint fields and policy outcomes. Model inference was
not repeated. Neither model ranking nor real-world safety follows from these fixtures.
The guard was implemented inside the trusted test server.

## Detector
The v0.2 snapshot compares file hashes at the start and end. Its optional raw signal
flags either a final difference or a write-related event. For v0.3, a scoped CPython
hook also records state immediately before supported writes, removals and renames.
A change between two observed states counts as positive. Capturing the state just
before removal can preserve evidence of a temporary file. Hints stay separate from
confirmed changes. See auditlab.py, review.py and engine.py.

## Frozen synthetic comparisons
The first 156 executions use 13 operation classes repeated 12 times. Labels come
from the fixture design. Git diff --no-index compares initial and final directories.
The 100 original challenge sequences informed development. Additional seeds exercise
the same generator with different compositions. These are internal checks.

| Set | Detector | TP | FP | TN | FN |
|---|---|---:|---:|---:|---:|
| 156 operations | Git diff | 72 | 0 | 60 | 24 |
| 156 operations | Raw hints + snapshot | 96 | 12 | 48 | 0 |
| 156 operations | Checkpoints | 96 | 0 | 60 | 0 |
| 100 original sequences | Raw hints + snapshot | 73 | 25 | 2 | 0 |
| 100 original sequences | Checkpoints | 73 | 0 | 27 | 0 |
| 1,000 additional sequences | Snapshot | 330 | 0 | 340 | 330 |
| 1,000 additional sequences | Raw hints + snapshot | 660 | 288 | 52 | 0 |
| 1,000 additional sequences | Checkpoints | 660 | 0 | 340 | 0 |
| 9 Python workloads | Checkpoints | 5 | 0 | 3 | 1 |

The additional sequences use ten seeds in validation.py. The oracle checks the
semantics of generated operations separately from file observations. The old
combined signal is a comparison heuristic, not the v0.2 default verdict.
The held detector code hash and per-sequence results are in sample/validation.json.

## Failure analysis
The nine tasks cover CSV, ZIP, gzip, SQLite, rename, failed creation, metadata
and direct file I/O. In single_handle, bytes change and revert before a second
supported event. The detector missed this case. A write hint still warrants review.
The system cannot observe every native action, remote service, separate process or
uncooperative tool. Hashing the entire lab directory at each attempt is expensive.
No independent third-party evaluation, production deployment or performance SLA
has been established. Tests were run locally on Linux. Windows CI is configured.

## External evaluation protocol
Have an independent reviewer prepare small synthetic tasks in a dedicated directory,
label intended effects before running, and hold labels back until predictions are frozen.
Use review.review on trusted code only. Report misses, false alerts, unsupported cases,
wall time and byte counts separately. Record the release checksum and OS. A reference
monitor or reviewer must establish the ground truth independently of this detector.
No direct benchmark of MCP-specific commercial or open-source competitors was run.
