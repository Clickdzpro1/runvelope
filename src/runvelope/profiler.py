"""Sample a launched workload and observed descendants without reading app contents."""
import math
import os
import platform
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

from .sizing import evaluate, summarize, recommendations


def host_info():
    cores = float(psutil.cpu_count() or 1)
    try:
        cores = min(cores, len(psutil.Process().cpu_affinity()))
    except (AttributeError, psutil.Error):
        pass
    memory = psutil.virtual_memory().total
    container_limit = False
    if platform.system() == "Linux":
        try:
            quota, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
            if quota != "max":
                cores = min(cores, int(quota) / int(period))
                container_limit = True
        except (OSError, ValueError, ZeroDivisionError):
            pass
        try:
            limit = Path("/sys/fs/cgroup/memory.max").read_text().strip()
            if limit != "max":
                memory = min(memory, int(limit))
                container_limit = True
        except (OSError, ValueError):
            pass
    return {
        "os": platform.system(), "architecture": platform.machine(),
        "logical_cpus": psutil.cpu_count() or 1, "usable_cpu_cores": max(0.01, cores),
        "memory_bytes": memory, "cgroup_v2_limit_detected": container_limit,
    }


def stop_processes(processes):
    # Process objects validate identity to avoid terminating reused PIDs.
    alive = []
    for proc in reversed(list(processes.values())):
        try:
            if proc.is_running():
                proc.terminate()
                alive.append(proc)
        except psutil.Error:
            pass
    _, alive = psutil.wait_procs(alive, timeout=2)
    for proc in alive:
        try:
            proc.kill()
        except psutil.Error:
            pass
    psutil.wait_procs(alive, timeout=2)


def profile(command, duration=30, interval=0.25, label="Local workload",
            observed_concurrency=1, target_concurrency=1):
    if not math.isfinite(duration) or not math.isfinite(interval) or duration <= 0 or interval < 0.05:
        raise ValueError("Duration must be positive and interval must be at least 0.05 seconds.")
    if observed_concurrency < 1 or target_concurrency < 1:
        raise ValueError("Concurrency must be at least one.")
    host = host_info()
    started_at = datetime.now(timezone.utc).isoformat()
    process = subprocess.Popen(
        command, shell=False, stdout=subprocess.DEVNULL, stderr=None,
        start_new_session=os.name != "nt",
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
    )
    known = {}
    previous = {}
    samples = []
    warnings = []
    denied = set()
    status = "completed"
    start = time.monotonic()
    previous_at = None
    psutil.cpu_percent(None)
    try:
        root = psutil.Process(process.pid)
        known[root.pid] = root
        while True:
            now = time.monotonic()
            elapsed = now - start
            # Continue following already discovered descendants if their parent exits.
            for tracked in list(known.values()):
                try:
                    for child in tracked.children(recursive=True):
                        known.setdefault(child.pid, child)
                except psutil.AccessDenied:
                    denied.add(tracked.pid)
                except psutil.Error:
                    pass
            rss = 0
            delta_cpu = 0.0
            count = 0
            for pid, proc in list(known.items()):
                try:
                    with proc.oneshot():
                        if not proc.is_running() or proc.status() == psutil.STATUS_ZOMBIE:
                            continue
                        identity = (pid, proc.create_time())
                        cpu_time = sum(proc.cpu_times()[:2])
                        rss += proc.memory_info().rss
                        count += 1
                    if previous_at is not None:
                        # A newly observed child's cumulative CPU is included once.
                        delta_cpu += max(0, cpu_time - previous.get(identity, 0))
                    previous[identity] = cpu_time
                except psutil.AccessDenied:
                    denied.add(pid)
                except psutil.Error:
                    pass
            available = psutil.virtual_memory().available
            if host["cgroup_v2_limit_detected"]:
                try:
                    usage = int(Path("/sys/fs/cgroup/memory.current").read_text())
                    available = min(available, max(0, host["memory_bytes"] - usage))
                except (OSError, ValueError):
                    pass
            if count:
                samples.append({
                    "seconds": round(elapsed, 4),
                    "cpu_cores": round(delta_cpu / max(now - previous_at, 0.001), 4) if previous_at else None,
                    "rss_bytes": rss, "processes": count,
                    "host_cpu_percent": psutil.cpu_percent(None),
                    "host_available_bytes": available,
                })
            previous_at = now
            exit_code = process.poll()
            if exit_code is not None:
                status = "completed" if exit_code == 0 else "failed"
                break
            if elapsed >= duration:
                status = "window_complete"
                break
            time.sleep(min(interval, max(0, duration - elapsed)))
    except psutil.NoSuchProcess:
        status = "completed" if process.poll() == 0 else "failed"
    except KeyboardInterrupt:
        status = "interrupted"
    finally:
        capture_duration = time.monotonic() - start
        # Only this command's observed process tree is owned and stopped.
        stop_processes(known)
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    if not samples:
        raise ValueError("Workload ended before it could be sampled. Run a longer representative task.")
    if denied:
        warnings.append("Some process statistics were inaccessible; measurements may be incomplete.")
    receipt = {
        "schema_version": 1, "tool": "runvelope", "tool_version": "0.1.0",
        "created_at": started_at, "label": label, "status": status,
        "exit_code": process.returncode if status in ("completed", "failed") else None,
        "duration_seconds": round(capture_duration, 3),
        "host": host,
        "workload": {"observed_concurrency": observed_concurrency, "target_concurrency": target_concurrency},
        "metrics": summarize(samples), "samples": samples, "warnings": warnings,
        "not_measured": ["GPU / VRAM", "Disk capacity and IOPS", "Network throughput",
                         "Remote API capacity, latency, tokens and cost", "Service-level objectives"],
    }
    receipt["recommendations"] = recommendations(receipt)
    receipt["warnings"] = evaluate(receipt)
    return receipt
