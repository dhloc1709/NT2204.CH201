"""
Query Prometheus để thu thập metrics từ OpenFaaS cho LSTM training.
Output: time series of invocation counts, latency, container start time.

Chạy:
  python query_prometheus.py --hours 24 --step 60s
"""
import requests
import pandas as pd
import argparse
from datetime import datetime, timedelta
from pathlib import Path

PROMETHEUS_URL = "http://localhost:9090"
from common import DIR_LOCAL
OUT_DIR = DIR_LOCAL

# Các query Prometheus cho OpenFaaS metrics
QUERIES = {
    "invocation_rate": 'rate(gateway_function_invocation_total[5m]) * 300',
    "invocation_total": 'gateway_function_invocation_total',
    "function_seconds_avg": 'rate(gateway_functions_seconds_sum[5m]) / rate(gateway_functions_seconds_count[5m])',
    "function_seconds_p95": 'histogram_quantile(0.95, rate(gateway_functions_seconds_bucket[5m]))',
    "service_count": 'gateway_service_count',
}


def query_range(query: str, start: datetime, end: datetime, step: str = "60s") -> pd.DataFrame:
    """Query Prometheus range API → DataFrame"""
    resp = requests.get(f"{PROMETHEUS_URL}/api/v1/query_range", params={
        "query": query,
        "start": start.isoformat() + "Z",
        "end": end.isoformat() + "Z",
        "step": step,
    })
    data = resp.json()
    if data["status"] != "success" or not data["data"]["result"]:
        return pd.DataFrame()

    results = []
    for series in data["data"]["result"]:
        fn = series["metric"].get("function_name", "unknown")
        points = [(pd.Timestamp(float(p[0]), unit="s"), float(p[1])) for p in series["values"]]
        df = pd.DataFrame(points, columns=["timestamp", "value"])
        df["function"] = fn
        df["metric"] = query
        results.append(df)

    return pd.concat(results) if results else pd.DataFrame()


def collect_metrics(hours: int, step: str = "60s"):
    """Thu thập tất cả metrics trong khoảng thời gian"""
    end = datetime.utcnow()
    start = end - timedelta(hours=hours)

    print(f"Collecting metrics from {start} to {end}")
    OUT_DIR.mkdir(exist_ok=True)

    all_data = []
    for name, query in QUERIES.items():
        print(f"  Querying {name}...", end=" ")
        df = query_range(query, start, end, step)
        if not df.empty:
            all_data.append(df)
            print(f"{len(df)} rows")
        else:
            print("no data")

    if all_data:
        combined = pd.concat(all_data)
        out_file = OUT_DIR / f"metrics_{end.strftime('%Y%m%d_%H%M')}.parquet"
        combined.to_parquet(out_file)
        print(f"\nSaved to {out_file} ({len(combined)} rows)")
    else:
        print("\nNo data collected")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--hours", type=int, default=1, help="Hours of data to collect")
    parser.add_argument("--step", default="60s", help="Query step size")
    args = parser.parse_args()
    collect_metrics(args.hours, args.step)
