---
name: runvelope
description: Measure the local CPU and RAM an app or agent uses and suggest machine sizes from a representative workload. Use for local resource sizing, deployment sizing, and comparing agent footprints.
---

Use Runvelope to create a portable machine receipt. Find a representative command and exercise real work, including startup, tool use and workers. If the workload is a server, arrange realistic requests during capture; an idle server cannot demonstrate production capacity.

Check `runvelope --version`. If unavailable, install from the user's local Runvelope checkout with `python -m pip install /path/to/runvelope`. Do not assume this package has been published to a registry.

Run `runvelope run --duration 60 --label "My app" --output runvelope-app -- COMMAND ARGS`. Capture launches the command and stops its observed process tree when the window ends. Use only a task the user intends to run; agents may invoke paid APIs or modify data.

Set `--observed-concurrency N` only to the concurrent work actually exercised. Use `--target-concurrency N` to explore another load, clearly labeling the result as linear extrapolation. Read the JSON receipt, show the three sizing suggestions and material warnings, and link the local HTML report.

Treat "minimum" as a candidate for a load test, "comfortable" as the default starting point, and "burst" as headroom for observed peaks. None is a proven minimum or universal maximum. CPU cores refer to the tested host's performance; shared pages can make summed RSS conservative. GPU, VRAM, disk, network and remote API capacity are unmeasured. If a run is short, failed, idle or saturated, explain that and repeat a representative test before recommending a purchase. Provisioning infrastructure requires its own user instruction.
