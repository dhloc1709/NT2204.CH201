# Step 6: Train LSTM Model

> **Ngày**: 2026-06-17

---

## Script: `scripts/train_lstm.py`

```bash
cd scripts && ../venv/bin/python3 train_lstm.py
```

## Architecture

```
Input (batch, 12, 26)
    ↓
LSTM(64, return_sequences=True) + Dropout(0.2)
    ↓
LSTM(32) + Dropout(0.2)
    ↓ take last timestep
Dense(16) + ReLU
    ↓
Dense(1) → predicted invocation count
```

- **Params**: 36,641
- **Loss**: MSE
- **Optimizer**: Adam (lr=1e-3, weight_decay=1e-5)
- **Scheduler**: ReduceLROnPlateau (patience=5, factor=0.5)
- **Early stopping**: patience=15
- **Train/Val/Test**: 2805/601/602

## Kết quả

| Metric | Value |
|--------|-------|
| Best epoch | 84 |
| Test MSE | 0.000784 |
| Test MAE | 0.020482 |
| Test RMSE | 0.027999 |
| Test R² | 0.7675 |

## Output files

```
models/
├── lstm_best.pt         # checkpoint tốt nhất
├── lstm_full.pt          # model đầy đủ (torch.save(model))
└── training_curves.png   # biểu đồ loss
```

## ❌ Lỗi gặp phải

### Lỗi #17: `_pickle.UnpicklingError: weights only load failed`

**Nguyên nhân**: PyTorch 2.6+ đổi default `torch.load` sang `weights_only=True`. Khi load full model (không phải state_dict), cần `weights_only=False`.

**CMD sửa**: Load qua checkpoint (state_dict) hoặc dùng `torch.load(path, weights_only=False)`.

---

```bash
# Requirements
venv/bin/pip install torch matplotlib
```
