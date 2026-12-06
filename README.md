# Runvelope — CPU & RAM sizing for apps and AI agents

![Runvelope: know what it takes to run](docs/banner.svg)

[![Tests](https://github.com/Clickdzpro1/runvelope/actions/workflows/ci.yml/badge.svg)](https://github.com/Clickdzpro1/runvelope/actions/workflows/ci.yml) · [MIT license](LICENSE) · **By [Clickdz.ai](https://clickdz.ai)**

**Know what it takes to run.**

Run an app, an agent, or a worker. Get a portable **machine receipt**: observed CPU and RAM, three machine-size suggestions, and an interactive report for exploring higher load.

Local-first. One runtime dependency. No account. No telemetry. MIT licensed.

> Version 0.1 is an experimental sizing assistant. It measures a representative run; it does not prove minimum hardware or predict a universal maximum.

Useful for **AI agent hardware requirements**, **self-hosted app sizing**, **cloud resource planning**, and **CPU/RAM profiling** before choosing a server.

## Quick start

Requires Python 3.10 or newer. Windows, macOS, and Linux are supported by the collector; see CI for tested versions.

Clone and install from GitHub (not yet published to PyPI):

```sh
git clone https://github.com/Clickdzpro1/runvelope.git
cd runvelope
```

From this checkout:

```sh
python -m pip install .
runvelope run --duration 30 -- python examples/workload.py --seconds 35 --workers 2
```

Or use uv without a permanent installation:

```sh
uv run --project . runvelope run --duration 30 -- python examples/workload.py --seconds 35 --workers 2
```

The `run` command writes `runvelope-receipt.html` by default. The `report` command writes `runvelope-report.html` by default and appends `.html` to an output name without that suffix. Open the HTML in any modern browser. The matching JSON is the machine-readable receipt.

On Windows, double-click **install.cmd** to install the CLI and its agent skill for this checkout. On macOS/Linux run `sh install.sh`. The installers require Python and create an isolated `.venv`; the skill goes into `.agents/skills/runvelope` in this checkout. They do not modify your global agent settings.

## Your workload

```sh
runvelope run --duration 60 --label "My agent" --output agent-size -- python agent.py
runvelope run --duration 60 --observed-concurrency 4 --target-concurrency 12 -- python workers.py
runvelope report agent-size.json --target-concurrency 8 --output agent-8.html
```

**The command starts real work.** It may incur API charges or change data. Run workloads you trust. The collector ends when the root command exits or the capture window ends, then stops its observed descendants. For servers, generate representative requests during capture; measuring an idle server will produce an idle-server estimate.

Arguments after `--` are passed directly, without a shell. Use an explicit interpreter or executable. Windows npm commands may require `cmd /c npm run start`. Shell expansions and pipelines require an explicit shell. Workload stdout is discarded so it cannot mix into the summary. Workload stderr remains visible in your terminal. Neither is stored in receipts. Existing receipts are preserved unless you pass `--force`.

## One skill, your agent

```sh
runvelope install-skill --directory .agents/skills
runvelope install-skill --directory .claude/skills
```

The skill is plain Markdown. Operators that support skills can use it; any other agent can call the CLI and read JSON. Installation is explicit and refuses to replace an existing skill unless `--force` is supplied. No model API key is needed by Runvelope.

## How sizing works

CPU is cumulative user + system time divided by elapsed wall time, summed across the observed process tree. One CPU core means one fully used logical CPU on the test host. RAM is the sum of resident memory (RSS) at each sample; shared pages can be counted more than once.

| Suggestion | CPU | Memory |
| --- | --- | --- |
| Minimum candidate | p95 observed cores / 0.90 | Peak RSS × 1.10 + 0.25 GiB |
| Comfortable starting point | p95 observed cores / 0.65 | Peak RSS × 1.35 + 0.25 GiB |
| Burst headroom | p99 cores / 0.50 after 20 intervals; otherwise provisional p95 / 0.50 | Peak RSS × 1.75 + 0.25 GiB |

CPU rounds up to whole vCPUs (at least one). RAM rounds up to quarter-GiB steps through 1 GiB, then powers of two. The 0.25 GiB allowance is a small OS/runtime reserve; real operating systems and sidecars may need more. These are inspectable heuristics, not performance guarantees or vendor recommendations.

Target concurrency multiplies observed CPU and RSS by target / observed concurrency. This assumes independent equivalent work and linear growth. It does not simulate requests, prove throughput, account for batching, or model a shared server's fixed memory. Validate the suggested size with a real target-load test and your own latency/error budget. Faster CPUs, bursting plans and different architectures can change results.

## What the receipt knows

- CPU and RAM over time, observed worker count, capture status, and available host limits.
- Warnings for short captures, insufficient samples, busy hosts, memory pressure, failed runs, and extrapolation.
- Three estimates and an editable load scenario, exportable as JSON.

GPU/VRAM, disk capacity/IOPS, network, remote API limits, token costs, and service latency are **unmeasured**. API-heavy agents may need little local compute while still being constrained remotely.

The polling collector can miss processes and bursts shorter than the sampling interval. It discovers descendants while their parents are alive; detached or fast-spawned workers can escape observation and cleanup. It is not process isolation. Linux cgroup v2 limits and CPU affinity are considered when available; nested quotas and cgroup v1 are not fully detected. An already constrained host cannot reveal latent demand.

## Privacy

No network requests are made by the profiler or report. Installing dependencies uses the package index. Receipts contain the title you choose, timestamps, OS/architecture, host capacity, and resource measurements. They exclude command arguments, environment variables, application logs, file contents, hostnames and process names. Review titles and host metadata before sharing. The HTML report works offline.

## Develop

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

Tests cover real process trees and cleanup, sizing boundaries, failed workloads, receipt privacy, HTML escaping, and installation. CI runs on Windows, macOS and Linux. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Support the project

If Runvelope helps you choose a smaller server or understand your agent's footprint, [star the repository](https://github.com/Clickdzpro1/runvelope) and share a reproducible workload. Stars help others discover it.

## FAQ

**How much RAM does my AI agent need?** Measure a representative run including tool calls and child workers. Runvelope reports observed local demand; remote model hosting is separate.

**Can it recommend a Vercel or cloud machine?** It produces provider-neutral vCPU and GiB estimates. Match them to a provider's plans, then validate latency and behavior under real target load.

**Is it a benchmark or load generator?** It is a process-tree resource profiler and machine-sizing assistant. Supply your own representative work or load test.

An open-source tool by **[Clickdz.ai](https://clickdz.ai)**. Created by **Fateh Sayad**, founder of [MAX](https://maxforce.dev).
