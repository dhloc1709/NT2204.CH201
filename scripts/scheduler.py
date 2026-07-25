#!/usr/bin/env python3
"""
Scheduler Service: Dự đoán invocation và pre-warm container.

Vòng lặp (mỗi 60s):
  1. Query Prometheus → metrics 60 phút gần nhất
  2. Feature engineering (time + lag + rolling)
  3. LSTM inference → predicted invocations (5 phút tới)
  4. Cost-aware decision → target warm containers
  5. Scale via K8s API (openfaas-fn namespace)

Usage:
  python scheduler.py --mode lstm --alpha 0.7 --interval 60
  python scheduler.py --mode dry-run --alpha 0.7 --interval 60
"""
import time
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime
from typing import Tuple

import numpy as np
import torch
import sys
sys.path.insert(0, str(Path(__file__).parent))

from train_lstm import LSTMPredictor
from common import (
    FUNCTIONS, FUNCTION_DIST, FUNCTION_NAMESPACE,
    WINDOW_SIZE, MIN_WARM, MAX_WARM, BUFFER_FACTOR, CAPACITY_PER_POD,
    FILE_LSTM_FINETUNED, FILE_SCALER,
    kubectl_scale, kubectl_scale_all, kubectl_get_replicas,
    get_invocation_history, get_invocation_history_fast,
    get_current_invocation_rate,
)

# Optional: Prometheus exporter cho demo Grafana (Cách A). Bọc try/except để
# thiếu prometheus_client thì scheduler vẫn chạy bình thường, chỉ không export.
try:
    import prediction_exporter as _exporter
except Exception:
    _exporter = None

DEFAULT_ALPHA = 0.7

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("scheduler")


# ═══════════════════════════════════════════════════════
# Feature Engineering (online inference)
# ═══════════════════════════════════════════════════════
def engineer_features_online(series) -> np.ndarray:
    """
    Tạo features giống pipeline training cho online inference.
    Series: pd.Series với index là timestamp, values là invocation count.
    Returns: (WINDOW_SIZE, 26) numpy array.
    """
    values = series.values[-WINDOW_SIZE:]
    latest = series.index[-1]

    hour_sin = np.sin(2 * np.pi * latest.hour / 24)
    hour_cos = np.cos(2 * np.pi * latest.hour / 24)
    day_sin = np.sin(2 * np.pi * latest.dayofweek / 7)
    day_cos = np.cos(2 * np.pi * latest.dayofweek / 7)
    hour_norm = latest.hour / 23.0
    is_weekend = 1 if latest.dayofweek >= 5 else 0

    features = []
    for i in range(WINDOW_SIZE):
        window_vals = values[:i + 1]
        lag_vals = [values[max(0, i - j)] for j in range(1, WINDOW_SIZE + 1)]
        roll_vals = window_vals[-12:] if len(window_vals) >= 1 else window_vals

        features.append([
            latest.hour, latest.dayofweek, is_weekend,
            hour_sin, hour_cos, day_sin, day_cos, hour_norm,
            *lag_vals,
            np.mean(window_vals[-1:]),        # rolling_avg_1w
            np.mean(roll_vals),                # rolling_avg_12w
            np.std(roll_vals) if len(roll_vals) > 1 else 0,  # rolling_std_12w
            np.min(roll_vals),                 # rolling_min_12w
            np.max(roll_vals),                 # rolling_max_12w
            sum(1 for v in reversed(window_vals) if v == 0),  # idle_steps
        ])
    return np.array(features, dtype=np.float32)


# ═══════════════════════════════════════════════════════
# LSTM Inference
# ═══════════════════════════════════════════════════════
def load_model() -> Tuple[LSTMPredictor, dict]:
    checkpoint = torch.load(FILE_LSTM_FINETUNED, map_location="cpu", weights_only=False)
    model = LSTMPredictor(checkpoint["input_dim"])
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    with open(FILE_SCALER) as f:
        scaler = json.load(f)
    return model, scaler


def predict(model, scaler, features: np.ndarray, scale_factor: float = 0.001) -> float:
    X_min = np.array(scaler["X"]["min_"])
    X_max = np.array(scaler["X"]["max_"])
    X_norm = (features - X_min) / (X_max - X_min + 1e-8)
    X_tensor = torch.tensor(X_norm, dtype=torch.float32).unsqueeze(0)
    with torch.no_grad():
        pred_norm = model(X_tensor).item()
    y_min = scaler["y"]["min_"][0]
    y_max = scaler["y"]["max_"][0]
    raw_pred = pred_norm * (y_max - y_min) + y_min
    return max(0.0, raw_pred * scale_factor)


# ═══════════════════════════════════════════════════════
# Cost-Aware Decision
# ═══════════════════════════════════════════════════════
def cost_aware_decision(predicted: float, current_warm: int,
                        alpha: float = DEFAULT_ALPHA) -> Tuple[int, float]:
    # Chặn trên: bug runaway-scaling trước đây không có chặn trên, khiến
    # target tăng vô hạn theo predicted và làm sập control-plane (615 pod
    # zombie). target ở đây là TỔNG (trước khi chia theo FUNCTION_DIST), nên
    # chặn ở MAX_WARM * số hàm -- chặn an toàn THẬT SỰ theo từng hàm nằm ở
    # run_scheduler() lúc gọi kubectl_scale() cho mỗi function (xem dưới).
    # Chia CAPACITY_PER_POD trước khi nhân buffer: predicted là SỐ INVOCATION
    # dự đoán, không phải số pod -- thiếu bước quy đổi này target luôn kẹp ở
    # trần bất kể traffic cao/thấp (kể cả lúc idle), xem CAPACITY_PER_POD ở
    # common.py.
    target = min(MAX_WARM * len(FUNCTIONS),
                 max(MIN_WARM, int(predicted / CAPACITY_PER_POD * BUFFER_FACTOR)))

    if target > current_warm:
        action, to_change = "WARM_UP", target - current_warm
    elif current_warm > target * 1.5:
        action, to_change = "COOL_DOWN", current_warm - target
    else:
        action, to_change = "KEEP", 0

    warm_ratio = min(current_warm / max(predicted, 1), 1.0)
    latency_score = 1.0 / (1.0 + warm_ratio)
    cost_score = current_warm / max(target, 1)
    cls = alpha * latency_score + (1 - alpha) * cost_score

    log.info(f"  Predicted: {predicted:.1f} inv/5min | Current warm: {current_warm} | "
             f"Target: {target} | Action: {action} | CLS: {cls:.3f}")
    return target, cls


# ═══════════════════════════════════════════════════════
# Main Loop
# ═══════════════════════════════════════════════════════
def run_scheduler(mode: str = "lstm", alpha: float = DEFAULT_ALPHA,
                  interval: int = 60, dry_run: bool = False,
                  keep_alive_count: int = 5, scale_factor: float = 1.0,
                  fast: bool = False, export_metrics: bool = False,
                  metrics_port: int = 9200):
    log.info(f"Starting Scheduler — mode={mode}, alpha={alpha}, interval={interval}s"
             + (" FAST" if fast else ""))
    log.info(f"scale_factor={scale_factor}")
    if dry_run:
        log.info("DRY RUN MODE")

    if export_metrics and _exporter is not None:
        _exporter.start(metrics_port)
        log.info(f"Prometheus exporter live on :{metrics_port}/metrics")
    elif export_metrics:
        log.warning("--export-metrics yêu cầu prometheus_client (pip install prometheus_client)")

    if mode == "lstm":
        model, scaler = load_model()
        log.info(f"LSTM loaded (input_dim={model.lstm1.input_size})")

    while True:
        try:
            log.info(f"--- Tick {datetime.now().strftime('%H:%M:%S')} ---")

            if mode == "no-pre-warm":
                kubectl_scale_all(0, dry_run)

            elif mode == "keep-alive":
                kubectl_scale_all(keep_alive_count, dry_run)

            elif mode == "lstm":
                if fast:
                    series = get_invocation_history_fast(12)
                else:
                    series = get_invocation_history(60)
                if len(series) < WINDOW_SIZE:
                    log.warning("Not enough data, skipping")
                    time.sleep(interval)
                    continue

                features = engineer_features_online(series)
                predicted = predict(model, scaler, features, scale_factor)
                # Blend với rate hiện tại để nhạy hơn với thay đổi traffic
                current_rate = get_current_invocation_rate()
                if current_rate > 0:
                    predicted = predicted * 0.5 + current_rate * 0.5
                warm_counts = kubectl_get_replicas()
                total_warm = sum(warm_counts.values())

                target_total, cls = cost_aware_decision(predicted, total_warm, alpha)

                if export_metrics and _exporter is not None:
                    _exporter.update(predicted=predicted, actual=current_rate,
                                     target=target_total, current=total_warm, cls=cls)

                for fn, ratio in FUNCTION_DIST.items():
                    # Chặn an toàn THẬT (per-function): tối đa MAX_WARM cho
                    # MỖI deployment riêng, khớp đúng với ngưỡng đã test thực
                    # nghiệm trên 1 deployment (xem comment MAX_WARM trong
                    # common.py) -- không áp lên tổng vì sẽ làm mọi hàm bị
                    # floor về 1, lệch không công bằng so với keep-alive.
                    fn_target = min(MAX_WARM, max(MIN_WARM, int(target_total * ratio)))
                    kubectl_scale(fn, fn_target, dry_run)

            time.sleep(interval)

        except KeyboardInterrupt:
            log.info("Scheduler stopped by user")
            break
        except Exception as e:
            log.error(f"Error: {e}")
            time.sleep(interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scheduler Service")
    parser.add_argument("--mode", choices=["no-pre-warm", "keep-alive", "lstm", "dry-run"],
                        default="dry-run")
    parser.add_argument("--alpha", type=float, default=DEFAULT_ALPHA)
    parser.add_argument("--interval", type=int, default=60)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--keep-alive", dest="keep_alive_count", type=int, default=5)
    parser.add_argument("--scale-factor", type=float, default=0.001,
                        help="Scale prediction (Azure->local)")
    parser.add_argument("--fast", action="store_true",
                        help="Fast mode: 12-min lookback instead of 60-min")
    parser.add_argument("--run-once", action="store_true")
    parser.add_argument("--export-metrics", action="store_true",
                        help="Bật Prometheus exporter :9200/metrics cho demo Grafana (Cách A)")
    parser.add_argument("--metrics-port", type=int, default=9200)
    args = parser.parse_args()

    if args.run_once:
        model, scaler = load_model()
        if args.fast:
            series = get_invocation_history_fast(12)
        else:
            series = get_invocation_history(60)
        if len(series) >= WINDOW_SIZE:
            features = engineer_features_online(series)
            predicted = predict(model, scaler, features, args.scale_factor)
            print(f"Predicted invocations (next 5min): {predicted:.1f}")
            warm_counts = kubectl_get_replicas()
            target, cls = cost_aware_decision(predicted, sum(warm_counts.values()), args.alpha)
            print(f"Target warm: {target} | CLS: {cls:.3f}")
        else:
            print(f"Not enough data: {len(series)}/{WINDOW_SIZE} points. "
                  f"Need at least {WINDOW_SIZE * 5} minutes of Prometheus data.")
    else:
        run_scheduler(args.mode, args.alpha, args.interval,
                      args.dry_run or args.mode == "dry-run", args.keep_alive_count,
                      args.scale_factor, args.fast,
                      args.export_metrics, args.metrics_port)
