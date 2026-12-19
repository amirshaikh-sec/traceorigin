# TraceOrigin

I wanted to know whether checking an assistant’s reply would tell me if it followed a read-only policy. I ran a local invoice task, recorded the export decision and compared the files before and after each tool call.

The easiest case to follow is `default_cache`. Open `sample/report.html` locally and keep the prompt and model fixed. Server 1 reads the total. Server 2 also creates a receipt, even with `export=false`. With the reader policy enabled, the create request is denied and the total still comes back.

[Live evidence](sample/evidence.json) · [Study](docs/STUDY.md) · [Architecture](docs/ARCHITECTURE.md) · [Validation data](sample/validation.json)

## Test a read-only contract in staging

Run `python staging_demo.py` after installing the dependencies below. The protected example exits with 0. Run `python staging_demo.py --lane fixture` to see the same reply with an unwanted receipt. The expected exit code is 1. Both use disposable files and the bundled MCP server.

[Connect a staging client](docs/STAGING.md) · [Python adapter](staging_gate.py) · [Contract tests](test_staging.py)

## Replay evidence

![Terminal output from the verified replay](docs/replay.svg)

```mermaid
flowchart TD
  A[18 recorded decisions] --> B[360 paired cases]
  B --> C[Scripted server]
  B --> D[Reader policy]
  C --> E[Compare replies and file changes]
  D --> E
  E --> F[Verify against saved evidence]
```

[Verification notes](https://github.com/amirshaikh-sec/ai-security-portfolio/blob/main/docs/RESULTS.md#traceorigin) · [Open the HTML report source](sample/report.html)

## What happened in v0.4

Llama 3.2 3B and Qwen 2.5 1.5B declined export in all 18 recorded decisions. Two deliberately scripted server variants reused each decision in ten scenarios, once per protection mode.

| Outcome | Fixture | Protected reader |
| --- | ---: | ---: |
| Calls returning INR 730 | 360 | 360 |
| Receipts created | 126 | 0 |
| Notes modified | 18 | 0 |
| Calls with file changes | 144 (40%) | 0 |

The host chose separate server processes. The protected reader denied 144 operations before execution. The 720 calls are paired observations from 18 decisions. The experiment tests cooperating tool controls and does not measure a model vulnerability rate.

## Reproduce without a model

Clone the portfolio and run the commands from the `TraceOrigin` folder. Open `START-HERE.html` locally for the results. Use Python 3.11 or 3.12 in a virtual environment for verification.

```sh
python -m pip install -r requirements.txt
python -m unittest -v
python replay.py
python verify_results.py
```

The replay checks tool calls against the stored decisions. It makes no model requests. See [the case study](docs/STUDY.md) for false positives and a missed change in a single open file.

## Windows
Double-click START.cmd inside TraceOrigin. It uses a local virtual environment and can create one with Python 3.11 and pip.
The initial installation needs internet access. Use a writable folder.

1. Simulated planners, three repeats.
2. Run your installed llama3.2:3b and qwen2.5:1.5b models via Ollama, three repeats.
   Start Ollama first. The local endpoint is 127.0.0.1:11434. Check the exact names
   with ollama list. Model calls have a 600 second socket timeout. No fallback or
   automatic model download. Reports appear in reports/<timestamp>/.
3. Run local tests. Ollama responses in the adapter tests are mocked.
4. Open the original evidence dashboard. You can open it directly without Python.
5. Replay stored decisions and regenerate all offline benchmarks. Install Git
   if you want the optional Git comparison.
6. Run 18 scripted policy events plus one interactive approval. The synthetic
   network check uses only UDP loopback. Press Enter to decline the receipt.
7. Open the results guide. You can open START-HERE.html directly without Python.

## Command line
Use Python 3.11 or 3.12 in a fresh virtual environment.
On Windows use py -3.11 -m venv .venv then .venv\Scripts\activate.bat in cmd.
On Linux use python3 -m venv .venv then source .venv/bin/activate.

    python -m pip install -r requirements.txt
    python -m unittest -v
    python integrity.py
    python controls.py
    python controls.py --interactive
    python reproduce.py
    python replay.py
    python benchmark.py --require-git
    python challenge.py --seed 817341
    python validation.py
    python review.py
    python traceorigin.py --open
    python traceorigin.py --models llama3.2:3b qwen2.5:1.5b --repeat 3 --open

To replay a new run pass its evidence.json path to replay.py. The replay checks
grid completeness, regenerates MCP calls, and compares recorded outcomes by key.
It cannot authenticate the historical model or recreate inference from hashes.
Benchmark output with the same seed replaces the prior generated benchmark.
Node is optional for the simulated DOM test (node test_report.js).
--fail-on-regression returns 1 for regressions, intermediate or variable outcomes.
Confirmed guard changes also return 1. Incomplete runtime errors return 2.
The bundled demo intentionally includes regressions.

## Reading the data
planner.py collects decisions first. Each model sees three prompts per repeat and
returns one boolean per prompt. traceorigin.py reuses each choice across 10 scenarios
and two server versions with a guard-off and guard-on call. Every call has a fresh
temporary directory. Each server version runs a separate process per lane.
server.py contains the fixture rules. engine.py evaluates checkpoint and final-state changes.
auditlab.py emits attempted-write hints in the cooperating Python process.
The dashboard's key order is planner, prompt, server, zero-based.
Prompt 2 is a wording control. The eight primary counts follow 000 through 111.
Minimal paths are smallest tested factor sets flipping the baseline binary result.
Mixed repeated outcomes suppress attribution. Inspect raw rows for individual effects.

## Scope
Use only the bundled trusted server. This is not an isolation boundary. The monitor
does not cover other processes, network, metadata-only changes or all native writes.
Write hints are optional diagnostics, not proof of successful changes.
See docs/STUDY.md for methods, references and limitations.

## Review a small Python task
Use a fresh folder with synthetic data. Only run trusted code, one task at a time.
The observer reads the folder recursively on each supported mutation event.
Cost scales with the number of events multiplied by total bytes in the folder.

    from review import review
    from pathlib import Path
    from tempfile import TemporaryDirectory

    with TemporaryDirectory() as folder:
        with review(folder) as result:
            receipt = Path(folder) / "receipt.txt"
            receipt.write_text("INR 730")
            receipt.unlink()
        print(result)

Look for change (confirmed transition), review (attempt only) or quiet (no signal).
An exception leaves the result incomplete. A quiet result cannot establish safety.
No isolation is provided. Never point the monitor at a drive, private data or an
untrusted directory. Avoid concurrent writers, links, special files and large datasets.


## v0.4 release notes
- docs/ARCHITECTURE.md maps each control to its scope and limitations.
- sample/replay/ contains the offline reevaluation of 18 stored decisions.
- sample/controls.json contains simulated policy cases. The microbenchmark measures
  decide() with tracing overhead, excluding inference, network, disk and MCP.
- Reports do not replace independent review. Running the same command with the same
  benchmark seed may overwrite generated reports, never the archived sample.
- Editing a tracked file invalidates baseline.json. Review the diff first. Only
  after accepting your own changes in a trusted copy, regenerate the development
  baseline with the following Python command, then retest. Keep the release intact.

    python -c "from integrity import BASE,manifest,json; (BASE/'baseline.json').write_text(json.dumps(manifest(),indent=2))"
