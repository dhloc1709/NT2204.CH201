#!/usr/bin/env python3
"""
Evaluate experiment results: so sánh 5 strategies x 4 workloads.

Đọc DATA THẬT từ data/experiments/*.json (do run_experiment.py tạo ra khi
chạy mỗi tổ hợp strategy x workload trên cluster thật). KHÔNG mock/hardcode
bất kỳ giá trị nào -- nếu một tổ hợp chưa có data, script in rõ "CHƯA CÓ
DỮ LIỆU" và bỏ trống, không suy diễn hay điền số ước lượng.
"""
import json
from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from common import DIR_EXPERIMENTS, DIR_EVALUATION, FILE_MODEL_COMPARISON

STRATEGIES = ["no-pre-warm", "keep-alive", "arima", "gboost", "lstm"]
WORKLOADS = ["bursty", "periodic", "diurnal", "sparse"]


def load_experiment_results() -> tuple:
    """Đọc tất cả file data/experiments/{strategy}_{workload}_*.json.

    Nếu một (strategy, workload) có nhiều file (chạy lại), lấy file MỚI NHẤT
    theo mtime. Loại các file có avg_p95_ms = 0 hoặc NaN (latency thật không
    bao giờ đúng 0ms; NaN nghĩa là 100% snapshot trong lần chạy đó không có
    đủ traffic để Prometheus tính histogram_quantile -- ví dụ thực tế:
    lstm_periodic chạy lúc 16:57 có toàn bộ 10/10 snapshot NaN vì 5 phút test
    rơi đúng vào pha idle của chu kỳ Periodic (10 phút idle/15 phút chu kỳ),
    xem Hạn chế trong report.tex). Các file có NaN MỘT PHẦN (không phải toàn
    bộ) vẫn được giữ -- pandas .mean(skipna=True) tự bỏ NaN khi tính trung
    bình, chỉ làm giảm số sample hiệu lực, không làm sai kết quả.

    Returns: (df kết quả hợp lệ, list file bị loại)
    """
    candidates = {}
    rejected = []
    for f in sorted(DIR_EXPERIMENTS.glob("*.json")):
        try:
            with open(f) as fh:
                data = json.load(fh)
            s = data.get("summary", {})
            strategy, workload = s.get("strategy"), s.get("workload")
            if strategy not in STRATEGIES or workload not in WORKLOADS:
                continue

            p95 = s.get("avg_p95_ms")
            if p95 is None or p95 == 0 or (isinstance(p95, float) and np.isnan(p95)):
                rejected.append((f.name, f"avg_p95_ms={p95} -- không có traffic đủ để đo (0/NaN), không phải kết quả thật"))
                continue

            snapshots = data.get("snapshots", [])
            valid_samples = sum(1 for sn in snapshots
                               if sn.get("p95_latency") is not None
                               and not (isinstance(sn.get("p95_latency"), float) and np.isnan(sn["p95_latency"])))

            key = (strategy, workload)
            mtime = f.stat().st_mtime
            if key not in candidates or mtime > candidates[key]["_mtime"]:
                candidates[key] = {
                    "strategy": strategy, "workload": workload,
                    "p95_latency_ms": p95,
                    "cold_start_rate": s.get("avg_cold_start_rate"),
                    "avg_replicas": s.get("avg_replicas"),
                    "samples": s.get("samples"),
                    "valid_samples": valid_samples,
                    "source_file": f.name,
                    "_mtime": mtime,
                }
        except Exception as e:
            rejected.append((f.name, f"lỗi đọc file: {e}"))

    df = pd.DataFrame(list(candidates.values()))
    if not df.empty:
        df = df.drop(columns=["_mtime"])
    return df, rejected


def report_coverage(df: pd.DataFrame, rejected: list):
    """In rõ tổ hợp nào đã có / chưa có / bị loại vì lỗi -- không che giấu gap."""
    have = set(zip(df["strategy"], df["workload"])) if not df.empty else set()
    missing = [(s, w) for s in STRATEGIES for w in WORKLOADS if (s, w) not in have]

    print(f"\nĐã có data thật hợp lệ: {len(have)}/{len(STRATEGIES) * len(WORKLOADS)} tổ hợp (strategy x workload)")
    if rejected:
        print(f"\nBỊ LOẠI ({len(rejected)} file, không phải data thật hợp lệ):")
        for name, reason in rejected:
            print(f"  - {name}: {reason}")
    if missing:
        print(f"\nCHƯA CÓ DỮ LIỆU ({len(missing)} tổ hợp, để trống, KHÔNG suy diễn):")
        for s, w in missing:
            print(f"  - {s} / {w}")
    return missing


def compute_cls(df: pd.DataFrame, alpha: float = 0.7) -> pd.DataFrame:
    """Cost-Latency Score (offline, so sánh giữa các strategy):
       CLS = alpha * norm(p95_latency) + (1-alpha) * norm(avg_replicas)
    Normalize min-max ngay trong tập data thật đang có (không so với số
    ngoài tập này) -- avg_replicas dùng làm proxy chi phí tài nguyên vì đồ
    án không có số liệu cost theo $ hoặc % capacity node thật."""
    df = df.copy()
    p95_max = df["p95_latency_ms"].max()
    rep_max = df["avg_replicas"].max()
    df["CLS"] = (alpha * (df["p95_latency_ms"] / p95_max if p95_max else 0.0)
                 + (1 - alpha) * (df["avg_replicas"] / rep_max if rep_max else 0.0))
    return df


def load_prediction_accuracy() -> pd.DataFrame:
    """Độ chính xác dự đoán Naive/ARIMA/GBoost/LSTM -- THẬT, từ train_baselines.py
    (huấn luyện + test trên Azure Functions Trace 2019 thật)."""
    if not FILE_MODEL_COMPARISON.exists():
        print(f"CHƯA CÓ: {FILE_MODEL_COMPARISON} -- chạy train_baselines.py trước")
        return pd.DataFrame()
    df = pd.read_csv(FILE_MODEL_COMPARISON)
    df = df[df["model"].str.contains("Test")].copy()
    df["model"] = df["model"].str.replace(" Test", "", regex=False)
    return df


def plot_comparison(df: pd.DataFrame):
    if df.empty:
        print("Không có data thật để vẽ biểu đồ so sánh strategy.")
        return
    fig, axes = plt.subplots(1, 3, figsize=(16, 5))
    for ax, col, title, ylabel in [
        (axes[0], "cold_start_rate", "Cold Start Rate", "Rate"),
        (axes[1], "p95_latency_ms", "p95 Latency (ms)", "ms"),
        (axes[2], "CLS", "Cost-Latency Score", "CLS (thấp hơn = tốt hơn)"),
    ]:
        pivot = df.pivot_table(values=col, index="workload", columns="strategy")
        pivot.plot(kind="bar", ax=ax)
        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.tick_params(axis="x", rotation=45)
    plt.tight_layout()
    plt.savefig(DIR_EVALUATION / "strategy_comparison.png", dpi=150)
    plt.close()
    print(f"Chart saved: {DIR_EVALUATION}/strategy_comparison.png (từ {len(df)} tổ hợp data thật)")


def plot_cls_tradeoff(df: pd.DataFrame):
    if df.empty:
        print("Không có data thật để vẽ trade-off.")
        return
    fig, ax = plt.subplots(figsize=(8, 6))
    markers = {"no-pre-warm": "x", "keep-alive": "s", "arima": "^", "gboost": "D", "lstm": "o"}
    colors = {"no-pre-warm": "gray", "keep-alive": "red", "arima": "orange", "gboost": "blue", "lstm": "green"}

    for s in df["strategy"].unique():
        sdf = df[df["strategy"] == s]
        ax.scatter(sdf["avg_replicas"].mean(), sdf["p95_latency_ms"].mean(),
                   marker=markers.get(s, "o"), color=colors.get(s, "black"),
                   s=150, label=f"{s} (n={len(sdf)})", zorder=5)

    ax.set_xlabel("Avg Replicas (proxy chi phí tài nguyên)")
    ax.set_ylabel("p95 Latency (ms)")
    ax.set_title("Latency vs Cost Trade-off (data thật)")
    ax.legend()
    ax.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(DIR_EVALUATION / "tradeoff.png", dpi=150)
    plt.close()
    print(f"Chart saved: {DIR_EVALUATION}/tradeoff.png")


def print_summary_table(df: pd.DataFrame):
    if df.empty:
        print("\nKhông có data thật nào để tổng hợp.")
        return None
    summary = df.groupby("strategy").agg(
        avg_cold_start=("cold_start_rate", "mean"),
        avg_p95=("p95_latency_ms", "mean"),
        avg_replicas=("avg_replicas", "mean"),
        avg_cls=("CLS", "mean"),
        n_workloads=("workload", "count"),
        total_valid_samples=("valid_samples", "sum"),
    ).round(3).sort_values("avg_cls")

    print("\n=== SUMMARY TABLE (trung bình trên các workload ĐÃ CÓ DATA THẬT) ===")
    print(summary.to_string())
    print("\nCLS = alpha*norm(p95) + (1-alpha)*norm(avg_replicas), alpha=0.7 (thấp hơn = tốt hơn)")
    print("n_workloads = số workload pattern đã có data thật cho strategy này (tối đa 4) -- "
          "nếu < 4, trung bình này KHÔNG đại diện đủ 4 pattern, phải nêu rõ trong report")
    print("total_valid_samples = tổng số snapshot p95 KHÔNG phải NaN trên tất cả workload "
          "(tối đa 40 = 4 workload x 10 snapshot/lần) -- thấp hơn nhiều nghĩa là kết quả "
          "dựa trên ít sample hơn lý tưởng, do traffic thấp trong cửa sổ 5 phút")
    return summary


if __name__ == "__main__":
    print("=" * 60)
    print("EVALUATION -- CHỈ DÙNG DATA THẬT (không mock/hardcode)")
    print("=" * 60)

    # ── Per-workload, per-strategy: data thật từ run_experiment.py ──
    exp_df, rejected = load_experiment_results()
    missing = report_coverage(exp_df, rejected)

    if not exp_df.empty:
        exp_df = compute_cls(exp_df)
        exp_df.to_csv(DIR_EVALUATION / "per_workload_results.csv", index=False)
        print(f"\nSaved: {DIR_EVALUATION}/per_workload_results.csv ({len(exp_df)} dòng)")
        plot_comparison(exp_df)
        plot_cls_tradeoff(exp_df)
        summary = print_summary_table(exp_df)
        if summary is not None:
            summary.to_csv(DIR_EVALUATION / "summary.csv")
            print(f"Saved: {DIR_EVALUATION}/summary.csv")

    # ── Độ chính xác dự đoán: data thật từ Azure test set ──
    pred = load_prediction_accuracy()
    if not pred.empty:
        print("\n=== PREDICTION ACCURACY (Azure test set, data thật) ===")
        print(pred[["model", "R2", "RMSE", "MAE"]]
              .sort_values("R2", ascending=False).to_string(index=False))
        pred.to_csv(DIR_EVALUATION / "prediction_accuracy.csv", index=False)
        print(f"Saved: {DIR_EVALUATION}/prediction_accuracy.csv")

    # ── Tham khảo: số liệu công bố trong Shahrad et al. 2020 (KHÔNG phải đo của đồ án) ──
    paper_ref = pd.DataFrame([
        {"strategy": "keep-alive", "cold_start_rate_paper": 0.02, "p95_latency_paper_ms": 180.0,
         "note": "Shahrad 2020 (USENIX ATC) -- Azure production, KHONG phai do cua do an"},
        {"strategy": "no-pre-warm", "cold_start_rate_paper": 0.65, "p95_latency_paper_ms": 1200.0,
         "note": "Shahrad 2020 (USENIX ATC) -- Azure production, KHONG phai do cua do an"},
    ])
    paper_ref.to_csv(DIR_EVALUATION / "paper_reference_estimates.csv", index=False)
    print("\n=== THAM KHẢO (KHÔNG phải đo của đồ án, chỉ để đối chiếu bối cảnh) ===")
    print(paper_ref.to_string(index=False))
    print(f"Saved: {DIR_EVALUATION}/paper_reference_estimates.csv")

    if missing:
        print(f"\n⚠️  {len(missing)} tổ hợp (strategy, workload) CHƯA có data thật -- "
              f"KHÔNG được điền số liệu cho các tổ hợp này vào report.")
