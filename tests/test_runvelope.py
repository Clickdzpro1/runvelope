import contextlib
import io
import json
import sys
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

import psutil
from runvelope.cli import main
from runvelope.profiler import profile
from runvelope.report import render
from runvelope.sizing import GIB, memory_tier, sizes


class SizingTests(unittest.TestCase):
    def test_rounding_and_headroom(self):
        m = {"peak_rss_bytes": GIB, "p95_cpu_cores": 1.2, "peak_cpu_cores": 2.1, "p99_cpu_cores": 2.1, "cpu_intervals": 40}
        result = sizes(m)
        self.assertEqual(result["minimum"], {"vcpu": 2, "memory_gib": 2.0})
        self.assertEqual(result["comfortable"], {"vcpu": 2, "memory_gib": 2.0})
        self.assertEqual(result["burst"], {"vcpu": 5, "memory_gib": 2.0})
        larger = sizes(m, 1, 4)
        for key in result:
            self.assertGreaterEqual(larger[key]["vcpu"], result[key]["vcpu"])
            self.assertGreaterEqual(larger[key]["memory_gib"], result[key]["memory_gib"])

    def test_memory_never_rounds_down(self):
        for value in (0, .1, .25, .26, .99, 1, 1.01, 2, 2.01, 35):
            self.assertGreaterEqual(memory_tier(value), value)

    def test_observed_concurrency_is_baseline(self):
        m = {"peak_rss_bytes": GIB, "p95_cpu_cores": 1.2, "peak_cpu_cores": 2.1, "p99_cpu_cores": 2.1, "cpu_intervals": 40}
        self.assertEqual(sizes(m, 4, 4), sizes(m, 1, 1))


class IntegrationTests(unittest.TestCase):
    def capture(self, script, **kwargs):
        return profile([sys.executable, "-c", script], interval=.05, **kwargs)

    def test_actual_workload_and_private_receipt(self):
        r = self.capture("import time; data=bytearray(24*1024*1024); time.sleep(.7)", duration=2)
        self.assertEqual(r["status"], "completed")
        self.assertGreater(r["metrics"]["peak_rss_bytes"], 20*1024*1024)
        self.assertGreater(r["metrics"]["cpu_intervals"], 3)
        self.assertIn("GPU / VRAM", r["not_measured"])
        text = json.dumps(r)
        self.assertNotIn("bytearray", text)
        self.assertNotIn("cmdline", text)
        self.assertNotIn("environ", text)

    def test_failure_preserves_exit_code(self):
        r = self.capture("import time,sys; time.sleep(.25); sys.exit(7)", duration=2)
        self.assertEqual(r["status"], "failed")
        self.assertEqual(r["exit_code"], 7)
        self.assertTrue(any("failed" in w for w in r["warnings"]))

    def test_window_stops_observed_workers(self):
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "child.pid"
            child = "import time; time.sleep(60)"
            script = ("import subprocess,sys,time,pathlib; "
                      f"p=subprocess.Popen([sys.executable,'-c',{child!r}]); "
                      f"pathlib.Path({str(marker)!r}).write_text(str(p.pid)); time.sleep(60)")
            r = self.capture(script, duration=1.2)
            self.assertEqual(r["status"], "window_complete")
            self.assertGreaterEqual(r["metrics"]["peak_processes"], 2)
            pid = int(marker.read_text())
            time.sleep(.1)
            try:
                proc = psutil.Process(pid)
                self.assertFalse(proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE)
            except psutil.NoSuchProcess:
                pass

    def test_html_cannot_break_out_of_embedded_json(self):
        r = self.capture("import time; time.sleep(.2)", duration=1)
        r["label"] = '</script><script>alert("unsafe")</script>'
        page = render(r)
        self.assertNotIn(r["label"], page)
        embedded = page.split('<script id="receipt" type="application/json">')[1].split("</script>")[0]
        self.assertEqual(json.loads(embedded)["label"], r["label"])
        self.assertNotIn("https://cdn.", page)

    def test_existing_receipt_blocks_launch(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "receipt"
            marker = Path(directory) / "launched"
            Path(str(output)+".json").write_text("keep")
            with contextlib.redirect_stderr(io.StringIO()):
                code = main(["run", "--output", str(output), "--", sys.executable,
                             "-c", f"open({str(marker)!r},'w').close()"])
            self.assertEqual(code, 2)
            self.assertFalse(marker.exists())
            self.assertEqual(Path(str(output)+".json").read_text(), "keep")

    def test_skill_installs_and_preserves_existing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["install-skill", "--directory", directory]), 0)
            target = Path(directory) / "runvelope" / "SKILL.md"
            self.assertIn("name: runvelope", target.read_text())
            target.write_text("my existing edits")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["install-skill", "--directory", directory]), 2)
            self.assertEqual(target.read_text(), "my existing edits")



class AuditRegressionTests(unittest.TestCase):
    def test_short_capture_ignores_a_single_cpu_spike_for_burst(self):
        metrics = {"peak_rss_bytes": GIB, "p95_cpu_cores": .2,
                   "peak_cpu_cores": 8, "p99_cpu_cores": 7, "cpu_intervals": 8}
        self.assertEqual(sizes(metrics)["burst"]["vcpu"], 1)
        metrics["peak_cpu_cores"] = .3
        self.assertEqual(sizes(metrics)["burst"]["vcpu"], 1)
        metrics["cpu_intervals"] = 20
        self.assertEqual(sizes(metrics)["burst"]["vcpu"], 14)

    def test_workload_stdout_is_hidden_and_stderr_is_visible(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "-m", "runvelope", "run", "--duration", "2",
                 "--output", str(Path(directory)/"capture"), "--", sys.executable, "-c",
                 "import time,sys; print('LEAKED',flush=True); print('EXPECTED_WARNING',file=sys.stderr,flush=True); time.sleep(.3)"],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("LEAKED", result.stdout)
            self.assertIn("EXPECTED_WARNING", result.stderr)

    def test_report_adds_html_and_checks_the_resolved_path(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/"report"
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(["report", str(Path(__file__).resolve().parents[1]/"docs/demo.json"), "--output", str(output)])
            self.assertEqual(code, 0)
            self.assertFalse(output.exists())
            html_path = Path(str(output)+".html")
            self.assertIn("<!doctype html>", html_path.read_text(encoding="utf-8"))
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["report", str(Path(__file__).resolve().parents[1]/"docs/demo.json"), "--output", str(output)]), 2)

    def test_old_receipt_falls_back_to_p95(self):
        metrics = {"peak_rss_bytes": GIB, "p95_cpu_cores": .2, "peak_cpu_cores": 8, "cpu_intervals": 40}
        self.assertEqual(sizes(metrics)["burst"]["vcpu"], 1)


if __name__ == "__main__":
    unittest.main()
