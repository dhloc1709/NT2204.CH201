"""
Shared module: Prometheus queries, K8s operations, paths, constants.
Dùng chung bởi tất cả scripts trong project.
"""
import subprocess
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd
import numpy as np
import requests

# ─── Project Root ───────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent

# ─── Paths ──────────────────────────────────────────────
DIR_DATA = ROOT / "data"
DIR_AZURE = DIR_DATA / "azure"
DIR_PROCESSED = DIR_DATA / "processed"
DIR_FEATURES = DIR_DATA / "features"
DIR_LOCAL = DIR_DATA / "local"
DIR_EXPERIMENTS = DIR_DATA / "experiments"
DIR_EVALUATION = DIR_DATA / "evaluation"
DIR_MODELS = ROOT / "models"
DIR_SCRIPTS = ROOT / "scripts"
DIR_LOCUST = ROOT / "locust"
DIR_INFRA = ROOT / "infra"

FILE_SCALER = DIR_FEATURES / "scaler_params.json"
FILE_LSTM_BEST = DIR_MODELS / "lstm_best.pt"
FILE_LSTM_FULL = DIR_MODELS / "lstm_full.pt"
FILE_LSTM_FINETUNED = DIR_MODELS / "lstm_finetuned.pt"
FILE_AZURE_5MIN = DIR_PROCESSED / "azure_invocations_5min.parquet"
FILE_AZURE_1MIN = DIR_PROCESSED / "azure_invocations_1min.parquet"
FILE_LOCAL_INV = DIR_LOCAL / "local_invocations.parquet"
FILE_MODEL_COMPARISON = DIR_MODELS / "model_comparison.csv"

# Đảm bảo thư mục tồn tại
for d in [DIR_DATA, DIR_PROCESSED, DIR_FEATURES, DIR_LOCAL,
          DIR_EXPERIMENTS, DIR_EVALUATION, DIR_MODELS]:
    d.mkdir(parents=True, exist_ok=True)

# ─── Constants ──────────────────────────────────────────
PROMETHEUS_URL = "http://localhost:9090"
OPENFAAS_URL = "http://127.0.0.1:8080"
FUNCTION_NAMESPACE = "openfaas-fn"
FUNCTIONS = ["fn-light", "fn-medium", "fn-heavy"]
FUNCTION_DIST = {"fn-light": 0.6, "fn-medium": 0.3, "fn-heavy": 0.1}
WINDOW_SIZE = 12
MIN_WARM = 1
BUFFER_FACTOR = 1.2

# ─── K8s Operations ─────────────────────────────────────
def kubectl_scale(fn_name: str, replicas: int, dry_run: bool = False):
    """Scale function deployment trong openfaas-fn namespace."""
    if dry_run:
        print(f"    [DRY-RUN] Would scale {fn_name} → {replicas} replicas")
        return

    result = subprocess.run(
        ["kubectl", "-n", FUNCTION_NAMESPACE, "scale", "deploy", fn_name,
         f"--replicas={replicas}"],
        capture_output=True, text=True, timeout=10)
    if result.returncode == 0:
        print(f"    Scaled {fn_name} → {replicas}")
    else:
        print(f"    Failed to scale {fn_name}: {result.stderr.strip()}")


def kubectl_get_replicas() -> Dict[str, int]:
    """Get current replica count cho tất cả functions."""
    counts = {}
    for fn in FUNCTIONS:
        try:
            result = subprocess.run(
                ["kubectl", "-n", FUNCTION_NAMESPACE, "get", "deploy", fn,
                 "-o", "jsonpath={.spec.replicas}"],
                capture_output=True, text=True, timeout=5)
            counts[fn] = int(result.stdout.strip()) if result.stdout.strip().isdigit() else 0
        except Exception:
            counts[fn] = 0
    return counts


def kubectl_scale_all(replicas: int, dry_run: bool = False):
    """Scale tất cả functions về cùng replicas."""
    for fn in FUNCTIONS:
        kubectl_scale(fn, replicas, dry_run)


# ─── Prometheus Queries ─────────────────────────────────
def prom_query_instant(query: str) -> float:
    """Prometheus instant query → single float value."""
    try:
        r = requests.get(f"{PROMETHEUS_URL}/api/v1/query",
                        params={"query": query}, timeout=10)
        data = r.json()
        if data["status"] == "success" and data["data"]["result"]:
            return float(data["data"]["result"][0]["value"][1])
    except Exception:
        pass
    return 0.0


def prom_query_range(query: str, lookback_minutes: int,
                     step: str = "300s") -> pd.Series:
    """Prometheus range query → time series."""
    end = datetime.utcnow()
    start = end - timedelta(minutes=lookback_minutes)
    try:
        r = requests.get(f"{PROMETHEUS_URL}/api/v1/query_range", params={
            "query": query,
            "start": start.isoformat() + "Z",
            "end": end.isoformat() + "Z",
            "step": step,
        }, timeout=10)
        data = r.json()
        if data["status"] != "success" or not data["data"]["result"]:
            return pd.Series(dtype=float)
        points = [(pd.Timestamp(float(p[0]), unit="s"), float(p[1]))
                  for p in data["data"]["result"][0]["values"]]
        return pd.Series({t: v for t, v in points})
    except Exception:
        return pd.Series(dtype=float)


# ─── OpenFaaS Metrics Helpers ───────────────────────────
def get_invocation_history(lookback_minutes: int = 60) -> pd.Series:
    """Lấy time series invocation count (5-min resolution)."""
    query = 'rate(gateway_function_invocation_total[5m]) * 300'
    series = prom_query_range(query, lookback_minutes, step="300s")
    if series.empty:
        idx = pd.date_range(
            datetime.utcnow() - timedelta(minutes=lookback_minutes),
            periods=lookback_minutes // 5, freq="5min")
        series = pd.Series(np.zeros(len(idx)), index=idx)
    return series


def get_current_invocation_rate() -> float:
    """Tổng invocation rate hiện tại (inv/5min)."""
    query = 'rate(gateway_function_invocation_total[5m]) * 300'
    r = requests.get(f"{PROMETHEUS_URL}/api/v1/query",
                    params={"query": query}, timeout=10)
    data = r.json()
    if data["status"] == "success" and data["data"]["result"]:
        return sum(float(s["value"][1]) for s in data["data"]["result"])
    return 0.0


def get_p95_latency() -> float:
    """p95 latency hiện tại (seconds)."""
    query = ('histogram_quantile(0.95, '
             'rate(gateway_functions_seconds_bucket[5m]))')
    return prom_query_instant(query)


def get_cold_start_rate() -> float:
    """Cold start rate hiện tại."""
    query = ('rate(gateway_function_invocation_started[5m]) / '
             'rate(gateway_function_invocation_total[5m])')
    return prom_query_instant(query)


# ─── Misc ───────────────────────────────────────────────
def call_function(fn_name: str, payload: str = "{}",
                  count: int = 5) -> Dict:
    """Gọi function và đo latency."""
    latencies = []
    for _ in range(count):
        start = time.time()
        r = requests.post(f"{OPENFAAS_URL}/function/{fn_name}",
                         data=payload, timeout=30)
        latencies.append((time.time() - start) * 1000)
    return {
        "avg_ms": sum(latencies) / len(latencies),
        "min_ms": min(latencies),
        "max_ms": max(latencies),
        "status": r.status_code,
    }
