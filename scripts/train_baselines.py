"""
Train baseline models và so sánh với LSTM.
Baselines: ARIMA (fast fit-once), GBoost (sklearn GradientBoostingRegressor — thay
cho XGBoost do lỗi libomp trên macOS, xem report Hạn chế), Naive (moving average).
"""
import pandas as pd
import numpy as np
import torch
import json
from common import DIR_FEATURES, DIR_MODELS, FILE_AZURE_5MIN, FILE_MODEL_COMPARISON

DEVICE = torch.device("cpu")


def load_raw_data():
    df = pd.read_parquet(FILE_AZURE_5MIN)
    return df["invocations_5min"].values


def split_ts(y):
    n = len(y)
    return y[:int(n*0.70)], y[int(n*0.70):int(n*0.85)], y[int(n*0.85):]


def metrics(y_true, y_pred, name):
    from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
    mse = mean_squared_error(y_true, y_pred)
    rmse = np.sqrt(mse)
    mae = mean_absolute_error(y_true, y_pred)
    r2 = r2_score(y_true, y_pred)
    print(f"  {name:12s}: MSE={mse:.2f} | RMSE={rmse:.2f} | MAE={mae:.2f} | R²={r2:.4f}")
    return {"model": name, "MSE": mse, "RMSE": rmse, "MAE": mae, "R2": r2}


# ─── Naive Baseline (simple 1-step-ahead) ───
def naive_forecast(train, test):
    """Naive: predict giá trị cuối cùng của train cho toàn bộ test"""
    return np.full(len(test), train[-1])


# ─── ARIMA (fit once, forecast all) ───
def arima_forecast(train, test, order=(5, 1, 0)):
    """ARIMA fit một lần trên train, forecast toàn bộ test"""
    from statsmodels.tsa.arima.model import ARIMA
    try:
        # Fit trên 300 điểm cuối (nhanh hơn)
        train_subset = train[-300:]
        model = ARIMA(train_subset, order=order)
        model_fit = model.fit()
        preds = model_fit.forecast(len(test))
        return np.array(preds)
    except Exception as e:
        print(f"    ARIMA fallback to naive: {e}")
        return naive_forecast(train, test)


# ─── XGBoost ───
def create_flat_features(y, window=12):
    X, y_out = [], []
    for i in range(len(y) - window):
        w = y[i:i + window]
        X.append([w[-1], np.mean(w), np.std(w), np.min(w), np.max(w),
                   w[-1] - w[0]])
        y_out.append(y[i + window])
    return np.array(X), np.array(y_out)


def xgboost_forecast(X_train, y_train_window, X_test):
    import xgboost as xgb
    model = xgb.XGBRegressor(n_estimators=80, max_depth=4, learning_rate=0.1,
                              random_state=42)
    model.fit(X_train, y_train_window)
    return model.predict(X_test)


# ─── LSTM ───
def lstm_load_and_predict():
    """Inference LSTM trên test set"""
    test_data = torch.load(DIR_FEATURES / "test.pt")
    X_test = test_data["X"]
    y_test = test_data["y"]

    with open(DIR_FEATURES / "scaler_params.json") as f:
        scaler = json.load(f)

    from train_lstm import LSTMPredictor
    checkpoint = torch.load(DIR_MODELS / "lstm_best.pt", map_location=DEVICE, weights_only=False)
    model = LSTMPredictor(checkpoint["input_dim"])
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()

    with torch.no_grad():
        preds_norm = model(X_test).numpy()

    y_min = scaler["y"]["min_"][0]
    y_max = scaler["y"]["max_"][0]
    preds = preds_norm * (y_max - y_min) + y_min
    actual = y_test.numpy().squeeze() * (y_max - y_min) + y_min

    # Align lengths (LSTM dùng sliding windows nên ít hơn)
    min_len = min(len(preds), len(actual))
    return actual[:min_len], preds[:min_len]


if __name__ == "__main__":
    print("=" * 50)
    print("Baseline Comparison: Naive vs ARIMA vs XGBoost vs LSTM")
    print("=" * 50)

    y = load_raw_data()
    y_train, y_val, y_test = split_ts(y)
    print(f"Sizes — Train: {len(y_train)} | Val: {len(y_val)} | Test: {len(y_test)}")

    results = []

    # ── Naive ──
    print("\n--- Naive (moving average) ---")
    nv = naive_forecast(y_train, y_test)
    results.append(metrics(y_test, nv, "Naive Test"))

    # ── ARIMA ──
    print("\n--- ARIMA(5,1,0) ---")
    arima_preds = arima_forecast(y_train, y_test)
    results.append(metrics(y_test, arima_preds, "ARIMA Test"))

    # ── Gradient Boosting (sklearn) ──
    print("\n--- GradientBoosting ---")
    from sklearn.ensemble import GradientBoostingRegressor
    y_all = np.concatenate([y_train, y_val, y_test])
    X_all, y_all_w = create_flat_features(y_all)
    n_train = max(0, len(y_train) - 12)
    n_val = n_train + max(0, len(y_val) - 12)
    n_test = n_val + max(0, len(y_test) - 12)

    gb = GradientBoostingRegressor(n_estimators=80, max_depth=4, learning_rate=0.1, random_state=42)
    gb.fit(X_all[:n_train], y_all_w[:n_train])
    gb_preds = gb.predict(X_all[n_val:n_test])
    results.append(metrics(y_all_w[n_val:n_test], gb_preds, "GBoost Test"))

    # ── LSTM ──
    print("\n--- LSTM ---")
    y_actual_lstm, y_pred_lstm = lstm_load_and_predict()
    results.append(metrics(y_actual_lstm, y_pred_lstm, "LSTM Test"))

    # ── Summary ──
    print("\n" + "=" * 50)
    print("=== COMPARISON SUMMARY ===")
    print("=" * 50)
    df = pd.DataFrame(results)
    print(df.to_string(index=False))

    df.to_csv(FILE_MODEL_COMPARISON, index=False)
    print(f"\nSaved to {FILE_MODEL_COMPARISON}")
