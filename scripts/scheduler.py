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
    WINDOW_SIZE, MIN_WARM, BUFFER_FACTOR,
    kubectl_scale, kubectl_scale_all, kubectl_get_replicas,
    get_invocation_history,
)

MODEL_PATH = Path("../models/lstm_best.pt")
SCALER_PATH = Path("../data/features/scaler_params.json")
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
    checkpoint = torch.load(MODEL_PATH, map_location="cpu", weights_only=False)
    model = LSTMPredictor(checkpoint["input_dim"])
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    with open(SCALER_PATH) as f:
        scaler = json.load(f)
    return model, scaler


def predict(model, scaler, features: np.ndarray) -> float:
    X_min = np.array(scaler["X"]["min_"])
    X_max = np.array(scaler["X"]["max_"])
    X_norm = (features - X_min) / (X_max - X_min + 1e-8)
    X_tensor = torch.tensor(X_norm, dtype=torch.float32).unsqueeze(0)
    with torch.no_grad():
        pred_norm = model(X_tensor).item()
    y_min = scaler["y"]["min_"][0]
    y_max = scaler["y"]["max_"][0]
    return max(0.0, pred_norm * (y_max - y_min) + y_min)


# ═══════════════════════════════════════════════════════
# Cost-Aware Decision
# ═══════════════════════════════════════════════════════
def cost_aware_decision(predicted: float, current_warm: int,
                        alpha: float = DEFAULT_ALPHA) -> Tuple[int, float]:
    target = max(MIN_WARM, int(predicted * BUFFER_FACTOR))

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
                  keep_alive_count: int = 5):
    log.info(f"Starting Scheduler — mode={mode}, alpha={alpha}, interval={interval}s")
    if dry_run:
        log.info("DRY RUN MODE")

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
                series = get_invocation_history(60)
                if len(series) < WINDOW_SIZE:
                    log.warning("Not enough data, skipping")
                    time.sleep(interval)
                    continue

                features = engineer_features_online(series)
                predicted = predict(model, scaler, features)
                warm_counts = kubectl_get_replicas()
                total_warm = sum(warm_counts.values())

                target_total, cls = cost_aware_decision(predicted, total_warm, alpha)
                for fn, ratio in FUNCTION_DIST.items():
                    fn_target = max(MIN_WARM, int(target_total * ratio))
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
    parser.add_argument("--run-once", action="store_true")
    args = parser.parse_args()

    if args.run_once:
        model, scaler = load_model()
        series = get_invocation_history(60)
        if len(series) >= WINDOW_SIZE:
            features = engineer_features_online(series)
            predicted = predict(model, scaler, features)
            print(f"Predicted invocations (next 5min): {predicted:.1f}")
            warm_counts = kubectl_get_replicas()
            target, cls = cost_aware_decision(predicted, sum(warm_counts.values()), args.alpha)
            print(f"Target warm: {target} | CLS: {cls:.3f}")
        else:
            print(f"Not enough data: {len(series)}/{WINDOW_SIZE} points. "
                  f"Need at least {WINDOW_SIZE * 5} minutes of Prometheus data.")
    else:
        run_scheduler(args.mode, args.alpha, args.interval,
                      args.dry_run or args.mode == "dry-run", args.keep_alive_count)
