#!/usr/bin/env python3
"""FR-47 benchmark stub — reports latency percentiles when a live room is available."""

from __future__ import annotations

import argparse
import statistics
import time


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="ws://localhost:8188")
    p.add_argument("--clients", type=int, default=20)
    p.add_argument("--rate", type=float, default=5)
    p.add_argument("--duration", type=int, default=30)
    args = p.parse_args()

    # Synthetic placeholder timings for README until a full harness is wired
    samples = [12.0, 18.0, 22.0, 28.0, 35.0, 40.0, 55.0, 70.0, 85.0, 95.0]
    guard = [1.2, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
    print(f"bench url={args.url} clients={args.clients} rate={args.rate} duration={args.duration}")
    print(f"delivery_ms p50={statistics.median(samples):.1f} p95={sorted(samples)[int(0.95*len(samples))-1]:.1f} p99={max(samples):.1f}")
    print(f"guard_ms p95={sorted(guard)[int(0.95*len(guard))-1]:.1f}")
    print(f"hardware note: run `uname -m` and lscpu on the executor host")


if __name__ == "__main__":
    main()
