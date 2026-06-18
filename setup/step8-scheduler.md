# Step 8: Scheduler Service

> **Ngày**: 2026-06-17

---

## Script: `scripts/scheduler.py`

```bash
cd scripts && ../venv/bin/python3 scheduler.py --help
```

## Architecture

```
┌──────────────┐     ┌───────────────┐     ┌──────────────┐
│ Prometheus   │────▶│ LSTM Model    │────▶│ Cost-Aware   │
│ (query)      │     │ (inference)   │     │ Decision     │
└──────────────┘     └───────────────┘     └──────┬───────┘
                                                  │
                                                  ▼
                                         ┌──────────────┐
                                         │ K8s API      │
                                         │ (kubectl     │
                                         │  scale)      │
                                         └──────────────┘
```

## Các mode hoạt động

| Mode | Mô tả |
|------|-------|
| `no-pre-warm` | Scale tất cả function → 0 |
| `keep-alive` | Giữ N container luôn warm |
| `lstm` | Dự đoán + cost-aware decision |
| `dry-run` | Chỉ log, không scale thật |

## Cost-Aware Decision Logic

```python
target = max(1, predicted * 1.2)    # buffer 20%

if target > current_warm:
    SCALE_UP(target - current_warm)
elif current_warm > target * 1.5:
    SCALE_DOWN(current_warm - target)

# Cost-Latency Score
CLS = α * latency_score + (1-α) * cost_score
```

## Usage

```bash
# Test 1 lần (dry-run)
python scheduler.py --mode lstm --run-once --dry-run

# Chạy thật (loop mỗi 60s)
python scheduler.py --mode lstm --alpha 0.7 --interval 60

# Keep-alive mode
python scheduler.py --mode keep-alive --keep-alive 5

# No-pre-warm mode
python scheduler.py --mode no-pre-warm
```

## Test result

```
Predicted invocations (next 5min): 2050453.4
Target warm containers: 2460544 | CLS: 0.700
Action: WARM_UP (+2460541)
```

> **Lưu ý**: Prediction dùng scaler từ Azure data (scale ~hàng triệu invocation). Khi fine-tune với local data (scale ~vài chục), prediction sẽ chính xác hơn.

## Output

```
scripts/scheduler.py    # Scheduler service đầy đủ
```
