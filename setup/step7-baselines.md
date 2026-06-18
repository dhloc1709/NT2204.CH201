# Step 7: Baseline Models & Comparison

> **Ngày**: 2026-06-17

---

## Script: `scripts/train_baselines.py`

```bash
cd scripts && ../venv/bin/python3 train_baselines.py
```

## Baselines

| Model | Method | Implementation |
|-------|--------|---------------|
| Naive | Predict last value = all future | `np.full(len(test), train[-1])` |
| ARIMA | ARIMA(5,1,0) fit-once, forecast-all | `statsmodels.tsa.arima.model.ARIMA` |
| Gradient Boosting | 80 trees, max_depth=4 | `sklearn.ensemble.GradientBoostingRegressor` |
| LSTM | Pre-trained from Step 6 | `LSTMPredictor` + scaler inverse |

## Kết quả (Test set)

| Model | MSE | RMSE | MAE | R² |
|-------|-----|------|-----|-----|
| Naive | 7.25e10 | 269,242 | 223,568 | **-0.88** ❌ |
| ARIMA | 4.58e10 | 213,959 | 170,476 | **-0.19** ❌ |
| GradientBoosting | 1.24e10 | 111,487 | 79,968 | **0.68** 🔶 |
| **LSTM** | **8.99e9** | **94,865** | **69,248** | **0.77** ✅ |

## Phân tích

- **Naive & ARIMA có R² âm**: Dữ liệu Azure production quá non-stationary (12.5B invocations/ngày), ARIMA với linear assumption không capture được pattern.
- **GradientBoosting R²=0.68**: Tree-based model xử lý non-linearity tốt hơn ARIMA.
- **LSTM R²=0.77**: Tốt nhất — LSTM học được temporal dependency dài hạn (12 steps = 60 phút lịch sử). Tốt hơn GBoost ~13%.

## ❌ Lỗi #16: XGBoost segfault (libomp crash on macOS)

**Triệu chứng**: Python crash với exit code 139 (SIGSEGV), error về `libomp.dylib`.

**Nguyên nhân**: XGBoost 3.x cần OpenMP runtime (`libomp`) — trên macOS M1/M2/M3, libomp từ brew có thể không tương thích với 1 số package, gây segfault.

**CMD sửa**: Thay bằng `GradientBoostingRegressor` từ `sklearn` — cùng là tree-based ensemble, không cần libomp, an toàn.

```bash
# Gỡ XGBoost
venv/bin/pip uninstall xgboost -y
```

## Output

```
models/
└── model_comparison.csv   # Bảng so sánh metrics
```

---

```bash
# Requirements
venv/bin/pip install statsmodels scikit-learn
```
