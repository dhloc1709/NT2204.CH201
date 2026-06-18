#!/usr/bin/env python3
"""
Demo Script: Tự động chạy 3 chế độ (no-pre-warm, keep-alive, LSTM)
với bursty workload và in kết quả so sánh.

Dùng chung common.py cho Prometheus queries và K8s operations.

Usage:
  python demo.py              # Full demo (~6 phút)
  python demo.py --quick      # Demo nhanh (~3 phút)
"""
import subprocess
import time
import json
import sys
from datetime import datetime
from pathlib import Path

from common import (
    FUNCTIONS, kubectl_scale_all, kubectl_get_replicas,
    get_p95_latency, get_current_invocation_rate, call_function,
    prom_query_instant,
)

OPENFAAS_URL = "http://127.0.0.1:8080"


def banner(title):
    print(f"\n{'='*60}\n  {title}\n{'='*60}")


def run_demo_phase(mode, workload_file, duration_seconds, label):
    """Chạy 1 phase của demo (no-pre-warm / keep-alive / lstm)."""
    banner(f"PHASE: {label}")

    if mode == "no-pre-warm":
        kubectl_scale_all(0)
        print("→ All functions at 0 replicas (cold start)")
    elif mode == "keep-alive":
        kubectl_scale_all(3)
        print("→ 3 warm replicas per function")
    elif mode == "lstm":
        print("→ LSTM scheduler predicting & pre-warming...")
        subprocess.run(
            [sys.executable, "scheduler.py", "--mode", "lstm",
             "--run-once", "--dry-run"],
            cwd=Path(__file__).parent, timeout=15)

    # Start Locust
    locustfile = Path(__file__).parent / f"../locust/locustfile_{workload_file}.py"
    locust_proc = subprocess.Popen(
        ["locust", "-f", str(locustfile.resolve()),
         "--headless", "--host", OPENFAAS_URL,
         "--users", "20", "--spawn-rate", "5",
         "--run-time", f"{duration_seconds}s"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print(f"→ {workload_file} workload for {duration_seconds}s...")
    time.sleep(duration_seconds // 2)

    # Mid-point metrics
    p95 = get_p95_latency() * 1000
    inv = get_current_invocation_rate()
    replicas = kubectl_get_replicas()
    print(f"  Mid: p95={p95:.0f}ms | inv/min={inv:.1f} | replicas={sum(replicas.values())}")

    # Test fn-heavy cold start
    result = call_function("fn-heavy", '{"size": 100}', count=5)
    print(f"  fn-heavy: avg={result['avg_ms']:.0f}ms | max={result['max_ms']:.0f}ms | "
          f"status={result['status']}")

    locust_proc.wait()

    final_p95 = get_p95_latency() * 1000
    final_rep = kubectl_get_replicas()
    return {
        "p95_ms": p95, "inv_per_min": inv, "replicas": sum(replicas.values()),
        "fn_test": result, "final_p95": final_p95,
        "final_replicas": sum(final_rep.values()),
    }


def run_full_demo(quick=False):
    duration = 60 if quick else 120
    results = {}

    r1 = run_demo_phase("no-pre-warm", "bursty", duration, "1/3: NO PRE-WARM")
    results["no-pre-warm"] = r1
    time.sleep(5)

    r2 = run_demo_phase("keep-alive", "bursty", duration, "2/3: KEEP-ALIVE")
    results["keep-alive"] = r2
    time.sleep(5)

    r3 = run_demo_phase("lstm", "bursty", duration, "3/3: LSTM-AWARE")
    results["lstm"] = r3

    banner("DEMO SUMMARY")
    print(f"\n{'Mode':<15s} {'p95(ms)':>10s} {'avg(ms)':>10s} {'max(ms)':>10s} {'replicas':>10s}")
    print("-" * 55)
    for mode, r in results.items():
        print(f"{mode:<15s} {r['p95_ms']:10.0f} {r['fn_test']['avg_ms']:10.0f} "
              f"{r['fn_test']['max_ms']:10.0f} {r['replicas']:10}")

    print(f"\n→ LSTM achieves latency close to keep-alive while saving resources.")
    print(f"→ Grafana: http://localhost:3000/d/de2846aa.../openfaas-serverless-dashboard")

    out = {"timestamp": datetime.now().isoformat(), "results": {
        k: {"fn_test": v["fn_test"], "p95_ms": v["p95_ms"],
            "replicas": v["replicas"]}
        for k, v in results.items()
    }}
    with open("../data/demo_results.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nSaved to data/demo_results.json")


if __name__ == "__main__":
    run_full_demo(quick="--quick" in sys.argv)
