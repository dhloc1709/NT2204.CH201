#!/usr/bin/env python3
"""
Experiment Runner: So sánh 5 strategies trên 4 workloads.

Usage:
  python run_experiment.py --strategy lstm --workload bursty --duration 10
  python run_experiment.py --all
"""
import subprocess
import sys
import time
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List

import pandas as pd
from common import (
    FUNCTIONS, FUNCTION_NAMESPACE, OPENFAAS_URL,
    kubectl_scale_all, kubectl_scale, kubectl_get_replicas,
    get_p95_latency, get_cold_start_rate, prom_query_instant,
)

from common import DIR_EXPERIMENTS
RESULTS_DIR = DIR_EXPERIMENTS

WORKLOADS = ["bursty", "periodic", "diurnal", "sparse"]
STRATEGIES = ["no-pre-warm", "keep-alive", "arima", "gboost", "lstm"]

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("experiment")


def start_locust(workload: str, duration: int, users: int = 20):
    locustfile = Path(__file__).parent / f"../locust/locustfile_{workload}.py"
    return subprocess.Popen(
        ["locust", "-f", str(locustfile.resolve()),
         "--headless", "--host", OPENFAAS_URL,
         "--users", str(users), "--spawn-rate", "5",
         "--run-time", f"{duration * 60}s"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def start_scheduler_mode(strategy: str, keep_alive: int = 5) -> subprocess.Popen:
    if strategy == "no-pre-warm":
        kubectl_scale_all(0)
        return None
    elif strategy == "keep-alive":
        kubectl_scale_all(keep_alive)
        return None
    elif strategy == "lstm":
        return subprocess.Popen(
            [sys.executable, "scheduler.py", "--mode", "lstm",
             "--interval", "30"],
            cwd=Path(__file__).parent,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif strategy in ("arima", "gboost"):
        return subprocess.Popen(
            [sys.executable, "scheduler_baseline.py", "--mode", strategy,
             "--interval", "30"],
            cwd=Path(__file__).parent,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        raise ValueError(f"Unknown strategy: {strategy}")


def collect_snapshots(duration_minutes: int, interval: int = 30) -> List[Dict]:
    """Thu thập metrics snapshots từ Prometheus trong suốt experiment."""
    snapshots = []
    for _ in range(duration_minutes * (60 // interval)):
        time.sleep(interval)
        snapshots.append({
            "timestamp": datetime.utcnow().isoformat(),
            "p95_latency": get_p95_latency() * 1000,
            "cold_start_rate": get_cold_start_rate(),
            "total_replicas": sum(kubectl_get_replicas().values()),
        })
    return snapshots


def run_single(strategy: str, workload: str, duration: int = 5) -> Dict:
    log.info(f"Running: {strategy}/{workload} ({duration}m)")

    locust_proc = start_locust(workload, duration)
    sched_proc = start_scheduler_mode(strategy)

    try:
        snapshots = collect_snapshots(duration)
    finally:
        if locust_proc: locust_proc.terminate()
        if sched_proc: sched_proc.terminate()
        kubectl_scale_all(1)  # reset

    df = pd.DataFrame(snapshots)
    summary = {
        "strategy": strategy, "workload": workload,
        "duration": duration,
        "avg_p95_ms": float(df["p95_latency"].mean()),
        "max_p95_ms": float(df["p95_latency"].max()),
        "avg_cold_start_rate": float(df["cold_start_rate"].mean()),
        "avg_replicas": float(df["total_replicas"].mean()),
        "samples": len(snapshots),
    }

    out = RESULTS_DIR / f"{strategy}_{workload}_{datetime.now():%Y%m%d_%H%M}.json"
    with open(out, "w") as f:
        json.dump({"summary": summary, "snapshots": snapshots}, f, indent=2)
    log.info(f"Done: {strategy}/{workload} → {out.name}")
    return summary


def run_all(duration: int = 5):
    results = []
    for strategy in STRATEGIES:
        for workload in WORKLOADS:
            try:
                results.append(run_single(strategy, workload, duration))
            except Exception as e:
                log.error(f"Failed {strategy}/{workload}: {e}")
    pd.DataFrame(results).to_csv(RESULTS_DIR / "all_results.csv", index=False)
    log.info(f"All done → {RESULTS_DIR}/all_results.csv")


if __name__ == "__main__":
    import sys
    parser = argparse.ArgumentParser()
    parser.add_argument("--strategy", choices=STRATEGIES)
    parser.add_argument("--workload", choices=WORKLOADS)
    parser.add_argument("--duration", type=int, default=5)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--lstm-only", action="store_true",
                        help="Chạy LSTM strategy với 4 workloads")
    args = parser.parse_args()

    if args.all:
        run_all(args.duration)
    elif args.lstm_only:
        results = []
        for wl in WORKLOADS:
            print(f"\n[{WORKLOADS.index(wl)+1}/4]")
            results.append(run_single("lstm", wl, args.duration))
        pd.DataFrame(results).to_csv(RESULTS_DIR / "workload_results_lstm.csv", index=False)
        log.info(f"LSTM-only done → {RESULTS_DIR}/workload_results_lstm.csv")
    elif args.strategy and args.workload:
        run_single(args.strategy, args.workload, args.duration)
    else:
        parser.print_help()
