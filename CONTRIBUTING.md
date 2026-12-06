# Contributing to Runvelope

Start with a reproducible workload, expected behavior, operating system, Python version, and the receipt's warnings. Remove private report titles and host details before sharing.

Install with `python -m pip install -e .`, then run `python -m unittest discover -s tests -v`.

Keep the core small, local-first, provider-neutral, and honest about uncertainty. Resource recommendations must be traceable to measured data and documented assumptions. Prefer tests using real small subprocesses for lifecycle behavior and fixed data for sizing calculations.

Before a pull request, verify the command's exit status, worker cleanup, JSON portability, and offline report. Do not add telemetry or external services to the default path.

Ideas worth exploring: cgroup-isolated measurement, request-level latency budgets, repeated load steps, opt-in GPU attribution, and measured comparisons between machines.
