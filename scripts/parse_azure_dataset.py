"""
Parse Azure Functions Trace Dataset 2019.
Input: 14 days of invocation count CSV files
Output: time series parquet + aggregate statistics

Mỗi file chứa 1440 cột (1 cột/phút) invocation count.
"""
import pandas as pd
import numpy as np
from pathlib import Path
import sys

DATA_DIR = Path("../data/azure")
OUT_DIR = Path("../data/processed")
OUT_DIR.mkdir(exist_ok=True)

def load_all_days():
    """Load 14 ngày invocation data, aggregate tổng invocations/phút"""
    all_days = []
    for day in range(1, 15):
        file = DATA_DIR / f"invocations_per_function_md.anon.d{day:02d}.csv"
        if not file.exists():
            print(f"Skip {file.name} (not found)")
            continue

        print(f"Loading day {day:02d}...", end=" ")
        df = pd.read_csv(file)
        # 1440 columns '1'..'1440' là invocation count mỗi phút
        min_cols = [str(i) for i in range(1, 1441)]

        # Tổng invocations mỗi phút (tất cả functions)
        minute_totals = df[min_cols].sum(axis=0).values  # shape: (1440,)
        all_days.append(minute_totals)
        print(f"total invocations: {int(minute_totals.sum()):,}")

    # Stack days: shape (14, 1440) → flatten thành time series
    ts = np.concatenate(all_days)  # shape: (14*1440,) = (20160,)
    minutes = pd.date_range(start="2019-07-14", periods=len(ts), freq="1min")
    ts_df = pd.DataFrame({"timestamp": minutes, "invocations": ts})
    return ts_df


def aggregate_5min(ts_df):
    """Resample về 5-minute windows (dùng cho LSTM prediction)"""
    ts_df = ts_df.set_index("timestamp")
    ts_5min = ts_df.resample("5min").sum().reset_index()
    ts_5min.columns = ["timestamp", "invocations_5min"]
    return ts_5min


def extract_features(ts_df):
    """Thêm time features cơ bản"""
    ts_df = ts_df.copy()
    ts_df["hour"] = ts_df["timestamp"].dt.hour
    ts_df["day_of_week"] = ts_df["timestamp"].dt.dayofweek
    ts_df["is_weekend"] = (ts_df["day_of_week"] >= 5).astype(int)
    return ts_df


if __name__ == "__main__":
    print("=" * 50)
    print("Azure Functions Trace 2019 — Parser")
    print("=" * 50)

    # Load
    ts = load_all_days()
    print(f"\nTime series: {len(ts)} minutes ({len(ts)/60/24:.1f} days)")
    print(f"Total invocations: {ts['invocations'].sum():,}")
    print(f"Avg invocations/min: {ts['invocations'].mean():.1f}")

    # 5-min aggregation
    ts_5min = aggregate_5min(ts)
    ts_5min = extract_features(ts_5min)
    print(f"\n5-min windows: {len(ts_5min)} samples")

    # Save
    ts.to_parquet(OUT_DIR / "azure_invocations_1min.parquet")
    ts_5min.to_parquet(OUT_DIR / "azure_invocations_5min.parquet")
    print(f"\nSaved to {OUT_DIR}/")
    print("\nSample:")
    print(ts_5min.head(10).to_string())
