"""Transparent, provider-independent heuristics; no cloud catalog or pricing."""
import math

GIB = 1024 ** 3


def quantile(values, q):
    ordered = sorted(values)
    if not ordered:
        return 0.0
    position = (len(ordered) - 1) * q
    low = math.floor(position)
    return ordered[low] + (ordered[math.ceil(position)] - ordered[low]) * (position - low)


def memory_tier(value):
    # Quarter-GiB steps below 1 GiB, then powers of two.
    if value <= 1:
        return max(0.25, math.ceil(value * 4) / 4)
    return float(2 ** math.ceil(math.log2(value)))


def sizes(metrics, observed_concurrency=1, target_concurrency=1):
    ratio = target_concurrency / observed_concurrency
    peak_ram = metrics["peak_rss_bytes"] / GIB * ratio
    cpu95 = metrics["p95_cpu_cores"] * ratio
    # Short captures use p95; raw maxima are too sensitive to scheduler noise.
    burst_cpu = metrics.get("p99_cpu_cores", metrics["p95_cpu_cores"]) if metrics.get("cpu_intervals", 0) >= 20 else metrics["p95_cpu_cores"]
    burst_cpu = max(burst_cpu * ratio, cpu95)
    # Fixed 256 MiB allowance is for an OS/runtime, not measured workload memory.
    def tier(cpu, ram):
        return {"vcpu": max(1, math.ceil(cpu)), "memory_gib": memory_tier(ram)}
    return {
        "minimum": tier(cpu95 / 0.90, peak_ram * 1.10 + 0.25),
        "comfortable": tier(cpu95 / 0.65, peak_ram * 1.35 + 0.25),
        "burst": tier(burst_cpu / 0.50, peak_ram * 1.75 + 0.25),
    }


def summarize(samples):
    if not samples:
        raise ValueError("No workload samples were collected.")
    cpu = [s["cpu_cores"] for s in samples if s["cpu_cores"] is not None]
    return {
        "peak_rss_bytes": max(s["rss_bytes"] for s in samples),
        "p95_rss_bytes": round(quantile([s["rss_bytes"] for s in samples], 0.95)),
        "p95_cpu_cores": round(quantile(cpu, 0.95), 4),
        "p99_cpu_cores": round(quantile(cpu, 0.99), 4),
        "peak_cpu_cores": round(max(cpu, default=0), 4),
        "mean_cpu_cores": round(sum(cpu) / len(cpu), 4) if cpu else 0,
        "peak_processes": max(s["processes"] for s in samples),
        "cpu_intervals": len(cpu),
    }


def recommendations(receipt, target=None):
    observed = receipt["workload"]["observed_concurrency"]
    target = target if target is not None else receipt["workload"]["target_concurrency"]
    if not math.isfinite(target) or target < 1:
        raise ValueError("Target concurrency must be at least one.")
    return sizes(receipt["metrics"], observed, target)


def evaluate(receipt):
    metrics = receipt["metrics"]
    extrapolation = "Concurrency is a linear what-if estimate, not a measured load test."
    warnings = [w for w in receipt.get("warnings", []) if w != extrapolation]
    if metrics["cpu_intervals"] < 20:
        warnings.append("Burst CPU is provisional: fewer than 20 intervals; using p95 with headroom instead of an unstable maximum.")
    if receipt["duration_seconds"] < 30:
        warnings.append("Short run: capture at least 30 seconds of representative work, including startup.")
    if metrics["cpu_intervals"] < 3:
        warnings.append("Too few CPU intervals to size reliably; repeat with a longer workload.")
    if receipt["status"] == "failed":
        warnings.append("Workload failed. Resolve the failure and repeat before using these estimates.")
    if receipt["status"] == "interrupted":
        warnings.append("Capture was interrupted; the workload may be incomplete.")
    if metrics["peak_cpu_cores"] >= receipt["host"]["usable_cpu_cores"] * 0.85:
        warnings.append("Workload approached the CPU limit. Actual demand may be higher than observed.")
    if any(s["host_cpu_percent"] >= 90 for s in receipt["samples"]):
        warnings.append("Host was busy. Other workloads may have distorted CPU timing.")
    if any(s["host_available_bytes"] < receipt["host"]["memory_bytes"] * 0.1 for s in receipt["samples"]):
        warnings.append("Host had little free memory. Repeat on a less constrained host.")
    if receipt["workload"]["target_concurrency"] != receipt["workload"]["observed_concurrency"]:
        warnings.append("Concurrency is a linear what-if estimate, not a measured load test.")
    return list(dict.fromkeys(warnings))
