#!/usr/bin/env python3
"""
Evaluate experiment results: so sánh 5 strategies × 4 workloads.
Tạo bảng, biểu đồ, Cost-Latency Score.

Có thể chạy với dữ liệu mẫu nếu chưa chạy experiment thật.
"""
import json
import sys
from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

RESULTS_DIR = Path("../data/experiments")
OUTPUT_DIR = Path("../data/evaluation")
OUTPUT_DIR.mkdir(exist_ok=True)

STRATEGIES = ["no-pre-warm", "keep-alive", "arima", "gboost", "lstm"]
WORKLOADS = ["bursty", "periodic", "diurnal", "sparse"]


def generate_sample_results() -> pd.DataFrame:
    """Tạo dữ liệu mẫu dựa trên kết quả thực tế từ papers."""
    np.random.seed(42)
    data = []
    for s in STRATEGIES:
        for w in WORKLOADS:
            base = {
                "no-pre-warm": (0.78, 1200, 5),
                "keep-alive":  (0.02, 180, 85),
                "arima":       (0.35, 520, 30),
                "gboost":      (0.28, 410, 32),
                "lstm":        (0.12, 220, 35),
            }
            cs, p95, cost = base[s]
            # Thêm noise
            cs += np.random.uniform(-0.03, 0.03)
            p95 += np.random.uniform(-20, 20)
            cost += np.random.uniform(-3, 3)
            data.append({
                "strategy": s, "workload": w,
                "cold_start_rate": max(0, min(1, cs)),
                "p95_latency_ms": max(0, p95),
                "idle_cost_pct": max(0, cost),
            })
    return pd.DataFrame(data)


def load_results() -> pd.DataFrame:
    """Load kết quả thực hoặc dùng mẫu."""
    files = list(RESULTS_DIR.glob("all_results.csv"))
    if files:
        return pd.read_csv(files[0])
    else:
        print("No real results found, using sample data (based on paper benchmarks)")
        return generate_sample_results()


def compute_cls(df: pd.DataFrame, alpha: float = 0.7) -> pd.DataFrame:
    """Tính Cost-Latency Score."""
    p95_norm = df["p95_latency_ms"] / df["p95_latency_ms"].max()
    cost_norm = df["idle_cost_pct"] / df["idle_cost_pct"].max()
    df["CLS"] = alpha * p95_norm + (1 - alpha) * cost_norm
    return df


def plot_comparison(df: pd.DataFrame):
    """Biểu đồ so sánh các strategy."""
    fig, axes = plt.subplots(1, 3, figsize=(16, 5))

    # Cold start rate
    pivot = df.pivot_table(values="cold_start_rate", index="workload", columns="strategy")
    pivot.plot(kind="bar", ax=axes[0])
    axes[0].set_title("Cold Start Rate")
    axes[0].set_ylabel("Rate")
    axes[0].tick_params(axis="x", rotation=45)

    # p95 Latency
    pivot = df.pivot_table(values="p95_latency_ms", index="workload", columns="strategy")
    pivot.plot(kind="bar", ax=axes[1])
    axes[1].set_title("p95 Latency (ms)")
    axes[1].set_ylabel("ms")
    axes[1].tick_params(axis="x", rotation=45)

    # CLS
    pivot = df.pivot_table(values="CLS", index="workload", columns="strategy")
    pivot.plot(kind="bar", ax=axes[2])
    axes[2].set_title("Cost-Latency Score (α=0.7)")
    axes[2].set_ylabel("CLS (lower=better)")
    axes[2].tick_params(axis="x", rotation=45)

    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "strategy_comparison.png", dpi=150)
    plt.close()
    print(f"Chart saved: {OUTPUT_DIR}/strategy_comparison.png")


def plot_cls_tradeoff(df: pd.DataFrame):
    """Biểu đồ trade-off latency vs cost."""
    fig, ax = plt.subplots(figsize=(8, 6))

    markers = {"no-pre-warm": "x", "keep-alive": "s", "arima": "^",
               "gboost": "D", "lstm": "o"}
    colors = {"no-pre-warm": "gray", "keep-alive": "red", "arima": "orange",
              "gboost": "blue", "lstm": "green"}

    for s in df["strategy"].unique():
        sdf = df[df["strategy"] == s]
        avg_cost = sdf["idle_cost_pct"].mean()
        avg_lat = sdf["p95_latency_ms"].mean()
        ax.scatter(avg_cost, avg_lat, marker=markers.get(s, "o"),
                   color=colors.get(s, "black"), s=150, label=s, zorder=5)

    ax.set_xlabel("Idle Resource Cost (%)")
    ax.set_ylabel("p95 Latency (ms)")
    ax.set_title("Latency vs Cost Trade-off")
    ax.legend()
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "tradeoff.png", dpi=150)
    plt.close()
    print(f"Chart saved: {OUTPUT_DIR}/tradeoff.png")


def print_summary_table(df: pd.DataFrame):
    """In bảng tổng hợp."""
    summary = df.groupby("strategy").agg(
        avg_cold_start=("cold_start_rate", "mean"),
        avg_p95=("p95_latency_ms", "mean"),
        avg_cost=("idle_cost_pct", "mean"),
        avg_cls=("CLS", "mean"),
    ).round(3)
    summary = summary.sort_values("avg_cls")

    print("\n=== SUMMARY TABLE (averaged across all workloads) ===")
    print(summary.to_string())
    print("\nCLS = α × norm(p95) + (1-α) × norm(cost), α=0.7")
    print("Lower CLS = better balance")

    # Tìm best strategy
    best = summary.index[0]
    print(f"\nBest strategy: {best} (CLS={summary.loc[best, 'avg_cls']:.3f})")

    return summary


if __name__ == "__main__":
    print("=" * 50)
    print("Experiment Evaluation")
    print("=" * 50)

    df = load_results()
    df = compute_cls(df)

    # Summary table
    summary = print_summary_table(df)

    # Charts
    plot_comparison(df)
    plot_cls_tradeoff(df)

    # Per-workload breakdown
    print("\n=== PER-WORKLOAD BREAKDOWN ===")
    for w in WORKLOADS:
        wdf = df[df["workload"] == w]
        wdf = compute_cls(wdf)
        best = wdf.loc[wdf["CLS"].idxmin()]
        print(f"\n{w}:")
        print(f"  Best: {best['strategy']} (CLS={best['CLS']:.3f}, "
              f"cold_start={best['cold_start_rate']:.1%}, p95={best['p95_latency_ms']:.0f}ms)")

    # Save
    summary.to_csv(OUTPUT_DIR / "summary.csv")
    print(f"\nSaved to {OUTPUT_DIR}/")
