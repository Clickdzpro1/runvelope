# Runvelope agent guide

Runvelope measures a trusted local workload's CPU and resident memory, then writes machine-size estimates and an offline report. Brand attribution: Clickdz.ai.

## Setup

Requires Python 3.10 or newer. From this checkout:

```sh
python -m pip install .
runvelope --version
```

The package is not yet published to PyPI. Do not suggest a registry install until publication is confirmed.

## Measure an app or agent

```sh
runvelope run --duration 60 --label "My app" --output app-size -- python app.py
```

Run a representative workload including startup, workers, tool calls, and actual requests for servers. An idle server cannot demonstrate production capacity. The tool starts real work and stops its observed process tree when capture ends or the root exits.

Set `--observed-concurrency N` to concurrent work actually exercised. `--target-concurrency N` is a linear what-if, not a load test.

Outputs are `app-size.json` and `app-size.html`. Read JSON fields `status`, `metrics`, `recommendations`, `warnings`, `not_measured`, and `workload`. Surface failures, short captures and saturated-host warnings beside any recommendation. Return the HTML path to the user.

```sh
runvelope report app-size.json --target-concurrency 8 --output app-eight.html
runvelope install-skill --directory .agents/skills
```

Existing reports and skills require `--force` to replace.

## Interpret results

Minimum is a candidate to validate; comfortable is a starting point; burst is extra headroom. None is a universal minimum or maximum. Report the tested host and workload assumptions. Short captures can produce provisional burst sizing; read the receipt and installed version before describing its exact formula.

CPU performance differs across hosts. RSS may count shared pages more than once. GPU/VRAM, disk, network, remote API throughput/cost, and latency are unmeasured. Linear concurrency can break with shared caches, GIL constraints, batching or memory pressure.

Use a real target-load test and an explicit latency/error budget before recommending a machine purchase. Infrastructure provisioning is a separate task.

## Project changes and validation

Code lives in `src/runvelope`; the installable skill is `src/runvelope/skill/SKILL.md`. Keep the CLI and HTML formulas aligned, preserve schema compatibility, and avoid adding telemetry or cloud dependencies to the default path.

```sh
python -m unittest discover -s tests -v
```

Tests cover real subprocesses and cleanup, output handling, HTML safety, sizing and skill installation. Check the current branch before editing and preserve unrelated user work.
