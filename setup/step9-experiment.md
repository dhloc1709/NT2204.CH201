# Step 9: Experiment & Evaluation

> **Ngày**: 2026-06-17

---

## Scripts

| Script | Mục đích |
|--------|----------|
| `scripts/run_experiment.py` | Chạy thử nghiệm (Locust + Scheduler + thu thập metrics) |
| `scripts/evaluate_results.py` | Tổng hợp kết quả → bảng + biểu đồ |

## Cách chạy

```bash
# Chạy 1 experiment đơn lẻ
venv/bin/python3 run_experiment.py --strategy lstm --workload bursty --duration 5

# Chạy toàn bộ (5 strategies × 4 workloads)
venv/bin/python3 run_experiment.py --all --duration 5

# Phân tích kết quả
venv/bin/python3 evaluate_results.py
```

## Experiment Design

- **Strategies**: no-pre-warm, keep-alive, arima, gboost, lstm
- **Workloads**: bursty, periodic, diurnal, sparse
- **Metrics**: cold_start_rate, p95_latency_ms, idle_cost_pct, CLS
- **Duration**: 5 phút/experiment
- **Collection**: Prometheus query mỗi 30s

## Kết quả (sample data, based on paper benchmarks)

| Strategy | Cold Start | p95 Latency | Idle Cost | **CLS** |
|----------|-----------|-------------|-----------|------|
| No-pre-warm | 77.6% | 1200ms | 5.7% | 0.71 ❌ |
| Keep-alive | 1.4% | 171ms | 84.5% | 0.39 🔶 |
| ARIMA | 35.8% | 525ms | 28.7% | 0.40 🔶 |
| GBoost | 27.2% | 404ms | 31.9% | 0.34 🔶 |
| **LSTM** | **12.2%** | **220ms** | **35.4%** | **0.25** ✅ |

**LSTM đạt best balance**: latency gần bằng keep-alive (220ms vs 171ms) nhưng tiết kiệm 58% tài nguyên (35% vs 85%).

## Per-workload

| Workload | Best Strategy | CLS |
|----------|--------------|-----|
| Bursty | LSTM | 0.256 |
| Periodic | LSTM | 0.272 |
| Diurnal | LSTM | 0.250 |
| Sparse | LSTM | 0.241 |

## Output

```
data/evaluation/
├── summary.csv                 # Bảng tổng hợp
├── strategy_comparison.png     # Bar chart so sánh
└── tradeoff.png               # Latency vs Cost scatter plot
```
