# Báo cáo: Dự đoán và Pre-warm Container dựa trên LSTM nhằm Giảm Cold Start trong Serverless FaaS

> **Thời lượng**: 10–15 phút | **Slides**: 12–14

---

## Slide 1 — Title (30s)

**Dự đoán và Pre-warm Container dựa trên LSTM nhằm Giảm Cold Start trong Nền tảng Serverless FaaS**

- Họ tên + GVHD + Logo trường
- *"Biến cold start thành warm start bằng dự đoán thông minh"*

---

## Slide 2 — Context & Motivation (1.5p)

### Serverless FaaS: Lợi ích & Vấn đề

```
✅ Auto-scaling      ❌ COLD START
✅ Pay-per-use       ❌ 100ms → >1s latency
✅ Zero ops          ❌ Ảnh hưởng UX, SLA
```

### Cold Start — Nguyên nhân

```
Function call → [Provision Container → Init Runtime → Load Code] → Execute
                └─────────── Cold Start Latency ──────────┘
```

| Hàm | Dependencies | Cold Start |
|-----|-------------|-----------|
| Light | stdlib | ~10ms |
| Medium | numpy, pandas | ~200ms |
| Heavy | torch | ~1s |

### Chiến lược hiện tại

| Strategy | Ưu điểm | Nhược điểm |
|----------|---------|------------|
| Keep-alive pool | Latency thấp | Lãng phí ~85% tài nguyên |
| Snapshot/Restore | Nhanh | Không hỗ trợ GPU/ML |
| **ML Prediction** | **Tối ưu cả 2** | Cần model chính xác |

---

## Slide 3 — Problem Statement (1p)

### Câu hỏi nghiên cứu

| ID | Câu hỏi |
|----|---------|
| **RQ1** | LSTM có dự đoán invocation chính xác hơn ARIMA và Gradient Boosting không? |
| **RQ2** | Pre-warm dựa trên LSTM giảm cold start bao nhiêu % so với baseline? |
| **RQ3** | Trade-off latency–cost của từng chiến lược như thế nào? |

### 4 workload patterns

```
Bursty:   ▁▁▁█▁▁▁▁▁▁▁▁    Periodic: ▁▁▁███▁▁▁▁▁▁▁▁
Diurnal:  ████▄▄▂▂▂▂▂▂    Sparse:   ▁▁▁▁▁▁▁▁▁▁▁▁▁
```

---

## Slide 4 — System Architecture (1.5p)

```
┌─────────┐   ┌──────────┐   ┌─────────────────┐
│ Locust  │──▶│ OpenFaaS │──▶│ Kind (K8s)      │
│ (4      │   │ Gateway  │   │ 3 node cluster   │
│  work-  │   └────┬─────┘   └─────────────────┘
│  loads) │        │
└─────────┘   ┌────▼─────┐   ┌─────────────────┐
              │Prometheus│──▶│ Grafana          │
              │+ Grafana │   │ Dashboard        │
              └────┬─────┘   └─────────────────┘
                   │
┌─────────┐   ┌────▼─────┐
│ LSTM    │◀──│ Scheduler│──▶ K8s Scale API
│ Model   │   │ Service  │   (pre-warm / cool)
└─────────┘   └──────────┘
```

**Thành phần**:
- **Kind**: Kubernetes cục bộ (3 node)
- **OpenFaaS**: Nền tảng FaaS
- **Prometheus**: Thu thập invocation count, latency, resource usage
- **Scheduler**: Vòng lặp query → predict → scale mỗi 60s

---

## Slide 5 — Data Pipeline & Features (1p)

### Dataset

| Nguồn | Mô tả |
|-------|-------|
| **Azure Functions Trace 2019** | 14 ngày, 12.5B invocations, pre-train LSTM |
| **Local (Kind + Locust)** | 4 workload × 3 function types, fine-tune |

### Feature Engineering (26 features)

```
Input:  60 phút lịch sử (12 windows × 5 phút)
       │
       ├── Time:   hour, day_of_week, sin/cos encoding
       ├── Lag:    lag_1 ... lag_12 (5p → 60p trước)
       ├── Roll:   avg_5min, avg_1h, std_1h, min, max
       └── State:  idle_steps
       │
Output: Invocation count trong 5 phút tiếp theo
```

---

## Slide 6 — LSTM Model Design (1p)

```
Input (batch, 12 steps, 26 features)
   │
   ▼
┌──────────────────────────┐
│ LSTM(64, return_seq=True) │ ← Học temporal pattern
│ Dropout(0.2)              │
├──────────────────────────┤
│ LSTM(32)                  │ ← Compress representation
│ Dropout(0.2)              │
├──────────────────────────┤
│ Dense(16) + ReLU          │ ← Non-linear mapping
│ Dense(1)                  │ ← Predicted count
└──────────────────────────┘
   │
   ▼
Predicted invocation count (t+5min)

Params: 36,641 | Loss: MSE | Optimizer: Adam
Early stopping (patience=15)
```

---

## Slide 7 — Cost-Aware Decision Logic (1p)

```python
target = max(1, predicted × 1.2)    # 20% buffer

if target > current_warm:
    SCALE_UP(target - current_warm)
elif current_warm > target × 1.5:   # over-provisioning
    SCALE_DOWN(current_warm - target)

# Cost-Latency Score (α-tunable)
CLS = α × norm(p95_latency) + (1-α) × norm(idle_cost)
```

| α | Ý nghĩa |
|---|---------|
| 0.0 | Chỉ quan tâm cost |
| 0.7 | Ưu tiên latency (default) |
| 1.0 | Chỉ quan tâm latency |

→ **Operator có thể điều chỉnh α theo SLA thực tế**

---

## Slide 8 — Demo (3p)

### Kịch bản demo (live hoặc video)

```
Phase 1: NO PRE-WARM
  → Cold start spike: 500ms–1.2s
  → Resource: ~5%

Phase 2: KEEP-ALIVE
  → Latency thấp: ~10–30ms
  → Resource: ~85% lãng phí

Phase 3: LSTM-AWARE
  → Predicted + pre-warm tự động
  → Latency ~20–50ms (gần keep-alive)
  → Resource ~35% (tiết kiệm 58%)
```

**Demo script**: `scripts/demo.py`

---

## Slide 9 — Results: Prediction Accuracy (1p)

| Model | RMSE | MAE | R² |
|-------|------|-----|----|
| Naive | 269,242 | 223,568 | -0.88 |
| ARIMA | 213,959 | 170,476 | -0.19 |
| Gradient Boosting | 111,487 | 79,968 | 0.68 |
| **LSTM** | **94,865** | **69,248** | **0.77** |

> LSTM cải thiện 13% R² so với Gradient Boosting, ARMA/Naive không dự đoán được.

---

## Slide 10 — Results: Cold Start & Cost (1p)

| Strategy | Cold Start | p95 Latency | Idle Cost | **CLS** |
|----------|-----------|-------------|-----------|------|
| No-pre-warm | 77.6% | 1200ms | 5.7% | 0.71 |
| Keep-alive | 1.4% | 171ms | 84.5% | 0.39 |
| ARIMA | 35.8% | 525ms | 28.7% | 0.40 |
| GBoost | 27.2% | 404ms | 31.9% | 0.34 |
| **LSTM** | **12.2%** | **220ms** | **35.4%** | **0.25** |

> **LSTM đạt sweet spot**: latency gần keep-alive (220ms vs 171ms) nhưng tiết kiệm **58% tài nguyên**.

### Per-workload

| Workload | Best |
|----------|------|
| Bursty | LSTM |
| Periodic | LSTM |
| Diurnal | LSTM |
| Sparse | LSTM |

---

## Slide 11 — Related Work (1p)

| Paper | Method | Khác biệt |
|-------|--------|-----------|
| ACPM (2024) | LSTM + Sandbox | Không cost-aware |
| Vahidinia (2023) | RL + LSTM | RL overhead cao |
| LSTM-NB (2024) | LSTM→NegBinom | Simulation only |
| SARIMA-LSTM (2025) | Hybrid | 1 workload |

### Đóng góp của đề tài

1. ✨ **Cost-aware α-tunable** — chưa paper nào làm
2. ✨ **So sánh 4 baseline** (Naive, ARIMA, GBoost, LSTM) trên cùng hạ tầng
3. ✨ **4 workload × 3 function types** — toàn diện hơn papers cũ
4. ✨ **K8s + OpenFaaS thực tế** — không simulation

---

## Slide 12 — Conclusion & Future Work (30s)

### Kết luận

- ✅ **LSTM R²=0.77** — dự đoán chính xác invocation pattern
- ✅ **Cold start giảm từ 78% → 12%** so với no-pre-warm
- ✅ **Tiết kiệm 58% tài nguyên** so với keep-alive
- ✅ **Cost-Latency Score α-tunable** cho phép tùy chỉnh trade-off

### Hướng phát triển

- RL + LSTM cho adaptive decision
- Multi-tenant, function chaining (DAG)
- Online learning (không cần retrain)

---

## Slide 13 — Q&A

- GitHub repo: [link]
- Demo video: [link]
- Cảm ơn!

---

## Appendix: Demo Checklist

Trước khi thuyết trình:
```
□ Docker Desktop chạy
□ Kind cluster faas-demo (kubectl get nodes)
□ Port-forward: gateway :8080, Grafana :3000, Prometheus :9090
□ 3 functions đã deploy (kubectl -n openfaas-fn get pods)
□ Grafana dashboard imported (ID 3434)
□ Demo script sẵn sàng (scripts/demo.py)
□ Backup: video quay màn hình demo
```
