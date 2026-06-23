"""
Merge Azure + local data, fine-tune LSTM.

Lưu ý: local data chỉ có ~12 points (từ data collection ngắn).
Trong production, cần chạy workload dài hơn (vài giờ-ngày) để có đủ data.
Script này demo pipeline hoàn chỉnh.
"""
import json
import sys
from pathlib import Path

import pandas as pd
import numpy as np
import torch

from common import DIR_DATA, DIR_MODELS, DIR_PROCESSED, DIR_FEATURES, FILE_LOCAL_INV, FILE_LSTM_BEST, FILE_LSTM_FINETUNED
sys.path.insert(0, str(Path(__file__).resolve().parent))

from train_lstm import LSTMPredictor


def load_and_merge():
    """Load Azure + local data, merge trên cùng timeline."""
    # Azure data (đã xử lý)
    azure = pd.read_parquet(FILE_AZURE_5MIN)
    print(f"Azure data: {len(azure)} rows, "
          f"avg={azure['invocations_5min'].mean():.0f} inv/5min")

    # Local data
    local_file = FILE_LOCAL_INV
    if local_file.exists():
        local = pd.read_parquet(local_file)
        print(f"Local data: {len(local)} rows, "
              f"avg={local['invocations_per_5min'].mean():.0f} inv/5min")

        # Resample local data to 5-min windows
        local = local.set_index("timestamp")
        local_5min = local["invocations_per_5min"].resample("5min").sum()
        local_5min = local_5min.reset_index()
        local_5min.columns = ["timestamp", "invocations_5min"]
        print(f"Local 5-min: {len(local_5min)} windows")
        print(f"Sample:\n{local_5min.to_string()}")
    else:
        print("No local data found — using Azure only")
        return azure

    # Combine (append local sau Azure — scale khác nhau nên cần normalize riêng)
    combined = pd.concat([azure, local_5min], ignore_index=True)
    print(f"\nCombined: {len(combined)} rows")
    return combined


def fine_tune_lstm(combined_df, epochs=10, lr=1e-4):
    """Fine-tune pre-trained LSTM trên combined data."""
    from feature_engineering import (
        add_time_features, add_lag_features, add_rolling_features,
        add_idle_features, normalize, create_sliding_windows
    )

    target = "invocations_5min"

    print(f"\n--- Fine-tuning LSTM ({epochs} epochs, lr={lr}) ---")

    # Feature engineering (reuse pipeline)
    df = add_time_features(combined_df)
    df = add_lag_features(df, target)
    df = add_rolling_features(df, target)
    df = add_idle_features(df, target)
    df = df.dropna().reset_index(drop=True)

    X_norm, y_norm, feature_names = normalize(df, target)
    X_win, y_win = create_sliding_windows(X_norm, y_norm, window_size=12)
    print(f"Features: {len(feature_names)}, Windows: {X_win.shape}")

    # Load pre-trained model
    checkpoint = torch.load(DIR_MODELS / "lstm_best.pt", map_location="cpu",
                            weights_only=False)
    model = LSTMPredictor(checkpoint["input_dim"])
    model.load_state_dict(checkpoint["model_state_dict"])
    print(f"Pre-trained model loaded (val_loss={checkpoint['val_loss']:.6f})")

    # Fine-tune với learning rate nhỏ
    import torch.optim as optim
    X_tensor = torch.tensor(X_win, dtype=torch.float32)
    y_tensor = torch.tensor(y_win, dtype=torch.float32).squeeze(-1)

    criterion = torch.nn.MSELoss()
    optimizer = optim.Adam(model.parameters(), lr=lr)
    model.train()

    losses = []
    for epoch in range(epochs):
        optimizer.zero_grad()
        pred = model(X_tensor)
        loss = criterion(pred, y_tensor)
        loss.backward()
        optimizer.step()
        losses.append(loss.item())
        if epoch % 5 == 0:
            print(f"  Epoch {epoch+1:3d}/{epochs} — Loss: {loss.item():.6f}")

    # Save fine-tuned model
    torch.save({
        "model_state_dict": model.state_dict(),
        "input_dim": checkpoint["input_dim"],
        "feature_names": feature_names,
        "val_loss": losses[-1],
        "fine_tuned": True,
    }, DIR_MODELS / "lstm_finetuned.pt")
    print(f"Fine-tuned model saved → models/lstm_finetuned.pt")
    print(f"Loss: {losses[0]:.6f} → {losses[-1]:.6f}")


if __name__ == "__main__":
    combined = load_and_merge()
    fine_tune_lstm(combined)
