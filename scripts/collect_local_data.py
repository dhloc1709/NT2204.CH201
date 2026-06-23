#!/usr/bin/env python3
"""
Thu thập local invocation data bằng cách chạy Locust workloads
và query Prometheus định kỳ.

Mỗi workload chạy 10 phút → tổng ~40 phút → ~8 data points (5-min).
Sau đó merge với Azure data để fine-tune LSTM.

Usage:
  python collect_local_data.py --duration 10
"""
import subprocess
import time
import sys
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd
import requests

from common import ROOT, DIR_LOCUST, DIR_LOCAL, PROMETHEUS_URL, OPENFAAS_URL
LOCUST_DIR = DIR_LOCUST
OUT_DIR = DIR_LOCAL

WORKLOADS = ["bursty", "periodic", "diurnal", "sparse"]


def run_workload_and_collect(workload: str, duration_min: int = 10):
    """Chạy 1 workload + thu thập metrics từ Prometheus."""
    print(f"\n{'='*50}")
    print(f"  Workload: {workload} — {duration_min} minutes")
    print(f"{'='*50}")

    # Start Locust
    locustfile = LOCUST_DIR / f"locustfile_{workload}.py"
    locust_proc = subprocess.Popen(
        ["locust", "-f", str(locustfile.resolve()),
         "--headless", "--host", OPENFAAS_URL,
         "--users", "20", "--spawn-rate", "5"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"  Locust PID={locust_proc.pid}")

    records = []
    end_time = datetime.utcnow() + timedelta(minutes=duration_min)

    while datetime.utcnow() < end_time:
        time.sleep(60)  # mỗi phút query 1 lần

        # Query tổng invocation count
        query = 'rate(gateway_function_invocation_total[5m]) * 300'
        try:
            r = requests.get(f"{PROMETHEUS_URL}/api/v1/query",
                            params={"query": query}, timeout=5)
            data = r.json()
            total_inv = 0.0
            if data["status"] == "success" and data["data"]["result"]:
                total_inv = sum(float(s["value"][1]) for s in data["data"]["result"])

            records.append({
                "timestamp": datetime.utcnow(),
                "invocations_per_5min": total_inv,
                "workload": workload,
            })
            print(f"  [{len(records):2d}] {total_inv:.1f} inv/5min")
        except Exception as e:
            print(f"  Query error: {e}")

    locust_proc.terminate()
    locust_proc.wait()
    time.sleep(5)  # để Prometheus kịp flush

    return records


if __name__ == "__main__":
    duration = int(sys.argv[1]) if len(sys.argv) > 1 else 10

    all_records = []
    for wl in WORKLOADS:
        records = run_workload_and_collect(wl, duration)
        all_records.extend(records)

    # Save
    df = pd.DataFrame(all_records)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp")
    df.to_parquet(OUT_DIR / "local_invocations.parquet")
    df.to_csv(OUT_DIR / "local_invocations.csv", index=False)

    print(f"\n{'='*50}")
    print(f"  Done! {len(df)} records saved to {OUT_DIR}/")
    print(f"  Time range: {df['timestamp'].min()} → {df['timestamp'].max()}")
    print(f"  Avg inv/5min: {df['invocations_per_5min'].mean():.1f}")
    print(f"{'='*50}")
