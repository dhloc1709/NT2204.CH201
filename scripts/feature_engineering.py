"""
Feature Engineering Pipeline cho LSTM cold start prediction.

Input:  azure_invocations_5min.parquet (hoặc local metrics)
Output: train.pt, val.pt, test.pt (PyTorch tensors)
        scaler.json (min-max params để inverse transform)

Pipeline:
  1. Time features: hour, day_of_week, is_weekend
  2. Lag features: lag_1..lag_12 (5p, 10p, ..., 60p trước)
  3. Rolling stats: rolling_avg_5min, rolling_avg_1h, rolling_std_5min
  4. Normalize (MinMaxScaler per feature)
  5. Sliding windows: (batch, window=12, features=N)
"""
import pandas as pd
import numpy as np
import json
from pathlib import Path
from sklearn.preprocessing import MinMaxScaler
import torch

from common import DIR_PROCESSED, DIR_FEATURES, FILE_AZURE_5MIN
DATA_DIR = DIR_PROCESSED
OUT_DIR = DIR_FEATURES

# Config
WINDOW_SIZE = 12       # 12 steps × 5 phút = 60 phút lịch sử
PREDICT_AHEAD = 1       # Dự đoán 1 step (5 phút) tiếp theo
TRAIN_RATIO = 0.70
VAL_RATIO = 0.15
TEST_RATIO = 0.15


def load_data(filepath = None) -> pd.DataFrame:
    """Load dữ liệu đã parse"""
    if filepath is None:
        filepath = FILE_AZURE_5MIN
    df = pd.read_parquet(filepath)
    print(f"Loaded {len(df)} rows from {filepath}")
    return df


def add_time_features(df: pd.DataFrame) -> pd.DataFrame:
    """hour (0-23), day_of_week (0-6), is_weekend (0/1)"""
    df = df.copy()
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)
    df["day_sin"] = np.sin(2 * np.pi * df["day_of_week"] / 7)
    df["day_cos"] = np.cos(2 * np.pi * df["day_of_week"] / 7)
    # Keep raw hour and is_weekend
    df["hour_norm"] = df["hour"] / 23.0
    return df


def add_lag_features(df: pd.DataFrame, target_col: str, lags: list = None) -> pd.DataFrame:
    """Lag features: invocation count N steps trước"""
    if lags is None:
        lags = list(range(1, WINDOW_SIZE + 1))  # lag_1..lag_12

    df = df.copy()
    for lag in lags:
        df[f"lag_{lag}"] = df[target_col].shift(lag)
    return df


def add_rolling_features(df: pd.DataFrame, target_col: str) -> pd.DataFrame:
    """Rolling statistics trên các cửa sổ khác nhau"""
    df = df.copy()
    # Rolling avg 5-min (1 step)
    df["rolling_avg_1w"] = df[target_col].rolling(window=1, min_periods=1).mean()
    # Rolling avg 1h (12 steps)
    df["rolling_avg_12w"] = df[target_col].rolling(window=12, min_periods=1).mean()
    # Rolling std 1h
    df["rolling_std_12w"] = df[target_col].rolling(window=12, min_periods=1).std()
    # Rolling min/max
    df["rolling_min_12w"] = df[target_col].rolling(window=12, min_periods=1).min()
    df["rolling_max_12w"] = df[target_col].rolling(window=12, min_periods=1).max()
    return df


def add_idle_features(df: pd.DataFrame, target_col: str) -> pd.DataFrame:
    """idle: số step liên tiếp invocation = 0 trước đó"""
    df = df.copy()
    idle = 0
    idle_values = []
    for v in df[target_col]:
        if v == 0:
            idle += 1
        else:
            idle = 0
        idle_values.append(idle)
    df["idle_steps"] = idle_values
    return df


def normalize(df: pd.DataFrame, target_col: str) -> tuple:
    """Normalize tất cả features về [0,1], save scaler"""
    feature_cols = [c for c in df.columns if c not in ("timestamp", target_col)]
    scaler_X = MinMaxScaler()
    scaler_y = MinMaxScaler()

    X_scaled = scaler_X.fit_transform(df[feature_cols].values)
    y_scaled = scaler_y.fit_transform(df[[target_col]].values)

    # Save scalers
    scaler_params = {
        "X": {"min_": scaler_X.data_min_.tolist(), "max_": scaler_X.data_max_.tolist(),
              "feature_names": feature_cols},
        "y": {"min_": scaler_y.data_min_.tolist(), "max_": scaler_y.data_max_.tolist(),
              "target": target_col}
    }
    with open(OUT_DIR / "scaler_params.json", "w") as f:
        json.dump(scaler_params, f, indent=2)
    print(f"Scaler saved. Features: {len(feature_cols)} → {feature_cols}")

    return X_scaled, y_scaled, feature_cols


def create_sliding_windows(X, y, window_size, predict_ahead=1):
    """Tạo sliding windows cho LSTM: (samples, window, features)"""
    X_windows, y_windows = [], []
    total = len(X) - window_size - predict_ahead + 1
    for i in range(total):
        X_windows.append(X[i:i + window_size])
        y_windows.append(y[i + window_size + predict_ahead - 1])
    return np.array(X_windows), np.array(y_windows)


def split_data(X, y, ratios=(0.70, 0.15, 0.15)):
    """Time-ordered split (không shuffle — quan trọng cho time series)"""
    n = len(X)
    train_end = int(n * ratios[0])
    val_end = int(n * (ratios[0] + ratios[1]))

    return (
        (X[:train_end], y[:train_end]),
        (X[train_end:val_end], y[train_end:val_end]),
        (X[val_end:], y[val_end:]),
    )


def save_splits(train, val, test, feature_names):
    """Save thành PyTorch tensors"""
    for name, (X, y) in zip(["train", "val", "test"], [train, val, test]):
        torch.save({
            "X": torch.tensor(X, dtype=torch.float32),
            "y": torch.tensor(y, dtype=torch.float32).squeeze(-1),
            "feature_names": feature_names,
        }, OUT_DIR / f"{name}.pt")
        print(f"  {name}: X={tuple(X.shape)}, y={tuple(y.shape)}")


if __name__ == "__main__":
    print("=" * 50)
    print("Feature Engineering Pipeline")
    print("=" * 50)

    # 1. Load
    df = load_data()
    target = "invocations_5min"

    # 2. Features
    df = add_time_features(df)
    df = add_lag_features(df, target)
    df = add_rolling_features(df, target)
    df = add_idle_features(df, target)

    # Drop NaN (từ lag và rolling)
    df = df.dropna().reset_index(drop=True)
    print(f"After feature engineering: {len(df)} rows, {len(df.columns)} columns")
    print(f"Columns: {list(df.columns)}")

    # 3. Normalize
    X_norm, y_norm, feature_names = normalize(df, target)
    print(f"X_norm shape: {X_norm.shape}")

    # 4. Sliding windows
    X_win, y_win = create_sliding_windows(X_norm, y_norm, WINDOW_SIZE, PREDICT_AHEAD)
    print(f"Windows: X={X_win.shape}, y={y_win.shape}")

    # 5. Split
    train, val, test = split_data(X_win, y_win)
    print(f"Split sizes — Train: {len(train[0])}, Val: {len(val[0])}, Test: {len(test[0])}")

    # 6. Save
    save_splits(train, val, test, feature_names)
    print("\nDone! Files saved to data/features/")
