"""A synthetic local workload for trying the profiler; not a production benchmark."""
import argparse
import hashlib
import subprocess
import sys
import time

parser = argparse.ArgumentParser()
parser.add_argument("--seconds", type=float, default=8)
parser.add_argument("--memory-mib", type=int, default=48)
parser.add_argument("--workers", type=int, default=0)
args = parser.parse_args()
workers = [subprocess.Popen([sys.executable, __file__, "--seconds", str(args.seconds),
                            "--memory-mib", str(args.memory_mib)]) for _ in range(args.workers)]
payload = bytearray(args.memory_mib * 1024 * 1024)
for offset in range(0, len(payload), 4096):
    payload[offset] = 1
deadline = time.monotonic() + args.seconds
while time.monotonic() < deadline:
    hashlib.pbkdf2_hmac("sha256", b"runvelope-demo", b"local", 10000)
    time.sleep(0.02)
for worker in workers:
    worker.wait()
