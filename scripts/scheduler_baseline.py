#!/usr/bin/env python3
"""
Baseline Scheduler Service: ARIMA hoặc GBoost cho cost-aware pre-warm decision.

Mirror cấu trúc của scheduler.py (--mode lstm) nhưng dùng model thống kê
(ARIMA) hoặc tree-based (Gradient Boosting) thay LSTM, để so sánh công bằng
trong cùng vòng lặp Scheduler -> Cost-Aware Decision -> K8s scale.

Refit model mỗi REFIT_EVERY tick (không refit mỗi giây) vì ARIMA/GBoost
refit tốn CPU hơn một lần forward-pass LSTM.

Usage:
  python scheduler_baseline.py --mode arima --interval 30 --fast
  python scheduler_baseline.py --mode gboost --interval 30 --fast
"""
import time
import argparse
import logging
from pathlib import Path
from typing import Tuple

import numpy as np
import sys
sys.path.insert(0, str(Path(__file__).parent))

from common import (
    FUNCTION_DIST, MIN_WARM, MAX_WARM, BUFFER_FACTOR,
    kubectl_scale, kubectl_get_replicas,
    get_invocation_history, get_invocation_history_fast,
)

DEFAULT_ALPHA = 0.7
REFIT_EVERY = 5  # refit ARIMA/GBoost mỗi N tick để tiết kiệm CPU

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("scheduler_baseline")


# ═══════════════════════════════════════════════════════
# ARIMA
# ═══════════════════════════════════════════════════════
def fit_predict_arima(history: np.ndarray) -> float:
    """Fit ARIMA(5,1,0) trên history, dự đoán 1 step tới.
    Cùng order với train_baselines.py::arima_forecast để nhất quán."""
    from statsmodels.tsa.arima.model import ARIMA
    try:
        train_subset = history[-300:] if len(history) > 300 else history
        model = ARIMA(train_subset, order=(5, 1, 0))
        fit = model.fit()
        pred = fit.forecast(1)
        return max(0.0, float(pred[0]))
    except Exception as e:
        log.warning(f"ARIMA fit thất bại ({e}), fallback giá trị cuối")
        return max(0.0, float(history[-1])) if len(history) else 0.0


# ═══════════════════════════════════════════════════════
# Gradient Boosting (sklearn) — cùng feature set với train_baselines.py
# ═══════════════════════════════════════════════════════
def _flat_features(window_vals: np.ndarray) -> list:
    w = window_vals
    return [w[-1], float(np.mean(w)), float(np.std(w)), float(np.min(w)),
            float(np.max(w)), w[-1] - w[0]]


def fit_predict_gboost(history: np.ndarray, window: int = 12) -> float:
    """Fit GBoost trên sliding windows của history, dự đoán step tới."""
    from sklearn.ensemble import GradientBoostingRegressor
    if len(history) < window + 5:
        return max(0.0, float(history[-1])) if len(history) else 0.0
    try:
        X, y = [], []
        for i in range(len(history) - window):
            w = history[i:i + window]
            X.append(_flat_features(w))
            y.append(history[i + window])
        model = GradientBoostingRegressor(n_estimators=80, max_depth=4,
                                          learning_rate=0.1, random_state=42)
        model.fit(np.array(X), np.array(y))
        x_last = np.array([_flat_features(history[-window:])])
        pred = model.predict(x_last)
        return max(0.0, float(pred[0]))
    except Exception as e:
        log.warning(f"GBoost fit thất bại ({e}), fallback giá trị cuối")
        return max(0.0, float(history[-1])) if len(history) else 0.0


# ═══════════════════════════════════════════════════════
# Cost-Aware Decision — CÙNG CÔNG THỨC với scheduler.py để CLS so sánh được
# ═══════════════════════════════════════════════════════
def cost_aware_decision(predicted: float, current_warm: int,
                        alpha: float = DEFAULT_ALPHA) -> Tuple[int, float]:
    # Cùng công thức với scheduler.py::cost_aware_decision -- target ở đây là
    # TỔNG trước khi chia FUNCTION_DIST, chặn per-function thật nằm ở run()
    # lúc gọi kubectl_scale() cho mỗi hàm. Phải giống scheduler.py để so sánh
    # LSTM vs ARIMA/GBoost công bằng (khác nhau ở chất lượng dự đoán, không
    # phải ở công thức scaling).
    target = max(MIN_WARM, min(int(predicted * BUFFER_FACTOR), MAX_WARM * len(FUNCTION_DIST)))

    warm_ratio = min(current_warm / max(predicted, 1), 1.0)
    latency_score = 1.0 / (1.0 + warm_ratio)
    cost_score = current_warm / max(target, 1)
    cls = alpha * latency_score + (1 - alpha) * cost_score
    return target, cls


# ═══════════════════════════════════════════════════════
# Main Loop
# ═══════════════════════════════════════════════════════
def run(mode: str, interval: int, alpha: float, scale_factor: float, fast: bool):
    log.info(f"Starting Baseline Scheduler — mode={mode}, alpha={alpha}, "
             f"scale_factor={scale_factor}, interval={interval}s, MAX_WARM={MAX_WARM}")
    predict_fn = fit_predict_arima if mode == "arima" else fit_predict_gboost

    tick = 0
    cached_pred = None
    while True:
        try:
            series = get_invocation_history_fast(12) if fast else get_invocation_history(60)
            if len(series) < 5:
                log.warning("Không đủ data, bỏ qua tick này")
                time.sleep(interval)
                continue

            history = series.values * scale_factor

            # Refit mỗi REFIT_EVERY tick để tiết kiệm CPU (ARIMA/GBoost refit
            # tốn hơn nhiều một lần forward-pass LSTM)
            if cached_pred is None or tick % REFIT_EVERY == 0:
                cached_pred = predict_fn(history)
            predicted = cached_pred

            warm_counts = kubectl_get_replicas()
            total_warm = sum(warm_counts.values())
            target_total, cls = cost_aware_decision(predicted, total_warm, alpha)

            for fn, ratio in FUNCTION_DIST.items():
                # Chặn per-function = MAX_WARM, khớp scheduler.py (xem comment
                # MAX_WARM trong common.py) -- không áp lên tổng.
                fn_target = min(MAX_WARM, max(MIN_WARM, int(target_total * ratio)))
                kubectl_scale(fn, fn_target)

            log.info(f"  [{mode}] Predicted: {predicted:.2f} | Warm: {total_warm} | "
                     f"Target: {target_total} | CLS: {cls:.3f}")
            tick += 1
            time.sleep(interval)

        except KeyboardInterrupt:
            log.info("Scheduler (baseline) stopped by user")
            break
        except Exception as e:
            log.error(f"Error: {e}")
            time.sleep(interval)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Baseline (ARIMA/GBoost) Scheduler Service")
    parser.add_argument("--mode", choices=["arima", "gboost"], required=True)
    parser.add_argument("--interval", type=int, default=30)
    parser.add_argument("--alpha", type=float, default=DEFAULT_ALPHA)
    parser.add_argument("--scale-factor", type=float, default=0.001,
                        help="Scale prediction (Azure->local) — cùng default với scheduler.py")
    parser.add_argument("--fast", action="store_true",
                        help="Fast mode: 12-min lookback thay vì 60-min")
    args = parser.parse_args()
    run(args.mode, args.interval, args.alpha, args.scale_factor, args.fast)
