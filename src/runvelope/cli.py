import argparse
import json
import math
import os
import sys
import tempfile
from importlib.resources import files
from pathlib import Path

from . import __version__
from .profiler import profile
from .report import render
from .sizing import recommendations, evaluate


def positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a finite positive number")
    return number


def concurrency(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least one")
    return number


def atomic_write(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
            name = output.name
            output.write(content)
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)


def parser():
    cli = argparse.ArgumentParser(
        description="Runvelope: find the machine your app or agent actually needs.",
        epilog="Reports stay local. Only run workloads you trust. No telemetry or account.",
    )
    cli.add_argument("--version", action="version", version=__version__)
    commands = cli.add_subparsers(dest="action", required=True)
    run = commands.add_parser("run", help="Measure any command and its process tree.")
    run.add_argument("--duration", type=positive, default=30, help="Capture window in seconds; stops the launched tree (default: 30).")
    run.add_argument("--interval", type=positive, default=0.25, help="Sampling interval, at least 0.05 seconds.")
    run.add_argument("--label", default="Local workload", help="Public-safe report title; commands are not saved.")
    run.add_argument("--observed-concurrency", type=concurrency, default=1, help="Concurrent jobs/users actually exercised.")
    run.add_argument("--target-concurrency", type=concurrency, help="Estimate a different load with linear scaling.")
    run.add_argument("--output", default="runvelope-receipt", help="File prefix for .json and .html receipts.")
    run.add_argument("--force", action="store_true", help="Replace existing receipts.")
    run.add_argument("command", nargs=argparse.REMAINDER, help="-- followed by your workload command.")
    inspect = commands.add_parser("report", help="Render a saved receipt and explore another concurrency.")
    inspect.add_argument("receipt", type=Path)
    inspect.add_argument("--target-concurrency", type=concurrency)
    inspect.add_argument("--output", type=Path, default=Path("runvelope-report.html"))
    inspect.add_argument("--force", action="store_true")
    skill = commands.add_parser("install-skill", help="Install into an explicit agent skills directory.")
    skill.add_argument("--directory", type=Path, required=True, help="For example .agents/skills or .claude/skills.")
    skill.add_argument("--force", action="store_true")
    return cli


def print_result(receipt):
    print("\nRunvelope / " + receipt["label"])
    print(f'Measured {receipt["duration_seconds"]:.1f}s | peak RAM {receipt["metrics"]["peak_rss_bytes"] / 1024**2:.0f} MiB | p95 CPU {receipt["metrics"]["p95_cpu_cores"]:.2f} cores')
    observed = receipt["workload"]["observed_concurrency"]
    target = receipt["workload"]["target_concurrency"]
    if target != observed:
        print(f"  Linear estimate: {observed} observed -> {target} target jobs; not a measured load test.")
    for name, size in receipt["recommendations"].items():
        print(f'  {name:12} {size["vcpu"]} vCPU / {size["memory_gib"]:g} GiB RAM')
    for warning in receipt["warnings"]:
        print("  Note: " + warning)
    print("Sizing estimates for this workload; validate under real target load.")


def main(argv=None):
    cli = parser()
    args = cli.parse_args(argv)
    try:
        if args.action == "install-skill":
            target = args.directory.expanduser().resolve() / "runvelope" / "SKILL.md"
            if target.exists() and not args.force:
                raise ValueError(f"Skill already exists: {target}. Use --force to replace it.")
            atomic_write(target, files("runvelope").joinpath("skill/SKILL.md").read_text(encoding="utf-8"))
            print(f"Installed Runvelope skill: {target}")
            return 0
        if args.action == "report":
            if args.output.suffix.lower() != ".html":
                args.output = Path(str(args.output) + ".html")
            if args.output.exists() and not args.force:
                raise ValueError("Output exists. Choose another path or use --force.")
            receipt = json.loads(args.receipt.read_text(encoding="utf-8"))
            if receipt.get("schema_version") != 1:
                raise ValueError("Unsupported receipt schema.")
            if args.target_concurrency is not None:
                receipt["workload"]["target_concurrency"] = args.target_concurrency
            receipt["recommendations"] = recommendations(receipt)
            receipt["warnings"] = evaluate(receipt)
            atomic_write(args.output, render(receipt))
            print_result(receipt)
            print(f"Open report: {args.output.resolve()}")
            return 0
        command = args.command
        if command[:1] == ["--"]:
            command = command[1:]
        if not command:
            cli.error("provide a workload after --, e.g. runvelope run -- python app.py")
        if args.interval < 0.05:
            cli.error("--interval must be at least 0.05")
        json_path = Path(args.output + ".json").resolve()
        html_path = Path(args.output + ".html").resolve()
        if not args.force and (json_path.exists() or html_path.exists()):
            raise ValueError("Receipt exists. Choose --output or use --force.")
        print(f"Measuring for up to {args.duration:g}s. The launched process tree stops when capture ends.", flush=True)
        receipt = profile(command, args.duration, args.interval, args.label,
                          args.observed_concurrency, args.target_concurrency or args.observed_concurrency)
        atomic_write(json_path, json.dumps(receipt, indent=2, allow_nan=False) + "\n")
        atomic_write(html_path, render(receipt))
        print_result(receipt)
        print(f"Machine receipt: {json_path}\nOpen report: {html_path}")
        if receipt["status"] == "interrupted":
            return 130
        if receipt["status"] == "failed":
            return receipt["exit_code"] if 0 < receipt["exit_code"] < 256 else 1
        return 0
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
        print(f"runvelope: {error}", file=sys.stderr)
        return 2
