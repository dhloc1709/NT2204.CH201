# Step 5: Feature Engineering Pipeline

> **Ngày**: 2026-06-17

---

## Script: `scripts/feature_engineering.py`

```bash
cd scripts && ../venv/bin/python3 feature_engineering.py
```

## Features (26 total)

| Category | Features | Count |
|----------|----------|-------|
| Time | hour, day_of_week, is_weekend | 3 |
| Time (cyclic) | hour_sin, hour_cos, day_sin, day_cos, hour_norm | 5 |
| Lag | lag_1 ... lag_12 | 12 |
| Rolling | avg_1w, avg_12w, std_12w, min_12w, max_12w | 5 |
| State | idle_steps | 1 |

## Kết quả

| Metric | Value |
|--------|-------|
| Input rows | 4,032 |
| After NaN drop | 4,020 |
| Sliding windows | 4,008 |
| Window shape | (12, 26) |
| Train | 2,805 (70%) |
| Val | 601 (15%) |
| Test | 602 (15%) |

## Output

```
data/features/
├── train.pt          # X=(2805,12,26) y=(2805,1)
├── val.pt            # X=(601,12,26) y=(601,1)
├── test.pt           # X=(602,12,26) y=(602,1)
└── scaler_params.json # MinMaxScaler params
```
