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
# Chốt từ test thực nghiệm trên cluster thật (2026-06-27): scale fn-heavy
# tăng dần 4 -> 5 -> 6 -> 8 replicas (1 deployment riêng lẻ), đợi ~30-40s mỗi
# lần. N=4 và N=5 luôn Running ổn định (0 Pending). N=6 và N=8 đều bị giữ lại
# ở 5 do control-plane (etcd) trên Kind/Docker Desktop xử lý reconcile trễ
# (apply request took too long, resourceVersion conflict loop trong
# kube-controller-manager) — không phải do thiếu CPU/RAM. 5 là ngưỡng ổn
# định tối đa quan sát được CHO 1 DEPLOYMENT. MAX_WARM = 3 (~60% của 5, có
# buffer an toàn) áp dụng PER-FUNCTION (sau khi chia theo FUNCTION_DIST),
# không phải tổng toàn bộ -- nếu áp lên tổng trước khi chia, mọi hàm sẽ luôn
# bị floor về đúng 1 replica (do FUNCTION_DIST có hàm chỉ chiếm 10-30%), làm
# so sánh với keep-alive (mặc định 5 replica/hàm) lệch không công bằng.
MAX_WARM = 3
BUFFER_FACTOR = 1.2

# Hệ số quy đổi "invocation dự đoán" (inv/5min) -> "số pod cần" -- trước đây
# KHÔNG có, nên predicted bị dùng thẳng làm số pod, khiến target luôn kẹp ở
# trần MAX_WARM*3 bất kể traffic cao hay thấp (kể cả lúc idle). Giá trị chọn
# bảo thủ hơn mức đã kiểm chứng thực nghiệm (2026-07-25): ép 3 pod (1/1/1)
# chịu traffic Locust thật tới ~29,700 inv/5min trong ~3 phút, 0% lỗi,
# latency không đổi -- 5000 để có biên an toàn (chưa stress-test tới ngưỡng
# vỡ thật của 1 pod).
CAPACITY_PER_POD = 5000

# Chặn cứng cuối cùng, độc lập với mọi logic phía trên (scheduler, experiment
# runner, UI, test tay...) -- runaway-scaling (615 pod zombie) lần trước xảy
# ra vì KHÔNG có bất kỳ chặn nào ở tầng nào cả. Đặt ngay tại kubectl_scale(),
# nơi DUY NHẤT thực sự gọi K8s API, để dù logic phía trên có bug gì trong
# tương lai cũng không thể tái diễn. Cho phép tới ngưỡng ổn định đã đo (5),
# cao hơn MAX_WARM (3) một chút để keep-alive mặc định (5/hàm) vẫn chạy được
# đúng như thiết kế, không bị chặn nhầm.
HARD_SAFETY_CAP = 5

# ─── K8s Operations ─────────────────────────────────────
def kubectl_scale(fn_name: str, replicas: int, dry_run: bool = False):
    """Scale function deployment trong openfaas-fn namespace.
    Luôn clamp vào [0, HARD_SAFETY_CAP] trước khi gọi K8s API, bất kể caller
    truyền gì -- xem comment HARD_SAFETY_CAP phía trên."""
    if replicas > HARD_SAFETY_CAP:
        print(f"    [SAFETY] {fn_name}: yêu cầu {replicas} replicas vượt "
              f"HARD_SAFETY_CAP={HARD_SAFETY_CAP}, đã giới hạn lại")
        replicas = HARD_SAFETY_CAP
    replicas = max(0, replicas)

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


def get_invocation_history_fast(lookback_minutes: int = 12) -> pd.Series:
    """Lấy time series invocation count (1-min resolution).
    Demo mode: chỉ cần 12 phút data thay vì 60 phút."""
    query = 'rate(gateway_function_invocation_total[1m]) * 60'
    series = prom_query_range(query, lookback_minutes, step="60s")
    idx = pd.date_range(end=datetime.utcnow().replace(microsecond=0),
                        periods=lookback_minutes, freq="1min")
    if series.empty:
        return pd.Series(np.zeros(len(idx)), index=idx)
    # Prometheus có thể thiếu vài điểm giữa cửa sổ (không rỗng hoàn toàn,
    # nhưng cũng không đủ -- vd ngay sau khi tự compact dữ liệu định kỳ,
    # xác nhận thật qua live test 2026-06-29: lỗ hổng ~8 phút sau 1 lần
    # compact, khiến scheduler bỏ qua tick liên tục dù traffic thật vẫn có).
    # Round timestamp về đúng phút rồi reindex + forward-fill để 1 lỗ hổng
    # ngắn không làm mất cả tick -- đây là robustness cho vận hành sống
    # (real-time), không phải suy diễn số liệu thực nghiệm cho báo cáo.
    series.index = series.index.round("1min")
    series = series.groupby(series.index).mean()
    series = series.reindex(idx, method="ffill").fillna(0.0)
    return series


def get_current_invocation_rate() -> float:
    """Tổng invocation rate hiện tại, quy đổi ra inv/5min (không phải cửa
    sổ đo). Cửa sổ ĐO là 1m, không phải 5m: chu kỳ locustfile_diurnal.py có
    pha "trung" chỉ dài 60s và pha "thấp" 165s -- cửa sổ 5m cũ dài hơn cả 2
    pha đó cộng lại nên luôn bị pha cao trước đó lẫn vào, khiến current_rate
    không bao giờ phản ánh đúng traffic thấp thật (xác nhận thực nghiệm
    2026-07-25: predicted vẫn ~35-45k dù req/s Locust đã tụt xuống ~30).
    Scrape interval Prometheus là 5s (xem infra/prometheus-values.yaml) nên
    cửa sổ 1m vẫn có 12 điểm, đủ ổn định, không nhiễu."""
    query = 'rate(gateway_function_invocation_total[1m]) * 300'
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


# Ngưỡng latency (giây) để coi 1 request là "có thể bị cold start" -- chọn
# theo bucket histogram (gateway_functions_seconds_bucket) có sẵn, dựa trên đo
# thật ngày 2026-06-27 trên cluster vừa rebuild: cold-call thử nghiệm (scale
# fn-heavy 0->1, gọi ngay) chỉ mất ~10ms, NHANH HƠN nhiều so với số 517ms ghi
# trong report/DEMO-RUNBOOK.md (§3) ở lần đo trước -- image đã cache sẵn ở
# container runtime nên cold start trên Kind cục bộ rất nhanh, không ổn định
# tuyệt đối qua các lần đo (xem Hạn chế trong report.tex). Set ngưỡng chặt
# hơn ước tính ban đầu để còn nhạy với baseline nhanh này. KHÔNG dùng chung 1
# ngưỡng cho cả 3 hàm vì baseline khác nhau theo độ phức tạp import/code.
COLD_START_THRESHOLD_S = {
    "fn-light": 0.01,    # > 10ms là bất thường cho hàm chỉ echo JSON
    "fn-medium": 0.05,   # > 50ms là bất thường cho pandas trên list nhỏ
    "fn-heavy": 0.1,     # > 100ms, ~10x warm-baseline đo thật (~10ms)
}


def get_cold_start_rate() -> float:
    """Cold start rate hiện tại -- ước lượng bằng latency-threshold heuristic.

    LƯU Ý QUAN TRỌNG: KHÔNG dùng
    rate(gateway_function_invocation_started)/rate(gateway_function_invocation_total)
    như bản trước -- đã verify trực tiếp trên gateway (kubectl exec ... /metrics):
    "started" là tổng request đã BẮT ĐẦU xử lý (HELP: "total number of function
    HTTP requests started"), gần như luôn bằng tổng request đã hoàn thành
    (started ~= total ở mọi thời điểm trừ vài request đang in-flight) --
    công thức đó đo "tỷ lệ request đã hoàn thành", không liên quan gì đến
    cold/warm, luôn ra ~1.0 hoặc NaN. OpenFaaS không expose cờ cold-start trực
    tiếp qua /metrics, nên đồ án dùng proxy: 1 request được tính là "có thể
    cold start" nếu latency vượt ngưỡng COLD_START_THRESHOLD_S của hàm đó.
    Đây là ước lượng (heuristic), không phải đo chính xác tuyệt đối -- ghi rõ
    điều này trong report khi trình bày số liệu cold-start.
    """
    parts_total, parts_slow = [], []
    for fn, threshold in COLD_START_THRESHOLD_S.items():
        parts_total.append(f'rate(gateway_functions_seconds_count{{function_name="{fn}.{FUNCTION_NAMESPACE}"}}[5m])')
        parts_slow.append(
            f'(rate(gateway_functions_seconds_count{{function_name="{fn}.{FUNCTION_NAMESPACE}"}}[5m]) - '
            f'rate(gateway_functions_seconds_bucket{{function_name="{fn}.{FUNCTION_NAMESPACE}",le="{threshold}"}}[5m]))'
        )
    query = f"clamp_min(sum({' + '.join(parts_slow)}), 0) / sum({' + '.join(parts_total)})"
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
