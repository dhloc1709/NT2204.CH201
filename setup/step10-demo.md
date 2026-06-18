# Step 10: Demo & Báo cáo

> **Ngày**: 2026-06-17

---

## Demo Script

**File**: `scripts/demo.py`

```bash
cd scripts && ../venv/bin/python3 demo.py --quick
```

### Kịch bản demo (3–6 phút)

```
Phase 1: NO PRE-WARM (2 phút)
  → Scale all functions → 0
  → Locust bursty workload
  → Cold start spike visible on Grafana
  → Measure: latency, cold start rate, replicas

Phase 2: KEEP-ALIVE (2 phút)
  → Keep 3 replicas per function always warm
  → Same workload
  → Low latency, high resource cost

Phase 3: LSTM-AWARE (2 phút)
  → Scheduler predicts + pre-warms
  → Same workload
  → Latency ≈ keep-alive, resource < keep-alive
```

### Demo artifacts

| File | Mục đích |
|------|----------|
| `scripts/demo.py` | Demo script tự động |
| `data/demo_results.json` | Kết quả demo |
| `data/evaluation/strategy_comparison.png` | Biểu đồ so sánh |
| `data/evaluation/tradeoff.png` | Latency vs Cost |

---

## Slides/Báo cáo

| File | Mục đích |
|------|----------|
| `report-slides.md` | Kịch bản 12 slides, 10–15 phút |
| **`report.md`** | **Báo cáo học thuật đầy đủ** (cơ sở lý thuyết, related work, methodology, results, 18 references) |

### Cấu trúc

1. Title (30s)
2. Context & Motivation (1.5p)
3. Problem Statement (1p)
4. System Architecture (1.5p)
5. Data Pipeline & Features (1p)
6. LSTM Model Design (1p)
7. Cost-Aware Decision (1p)
8. **Demo** (3p)
9. Results: Prediction (1p)
10. Results: Cold Start & Cost (1p)
11. Related Work (1p)
12. Conclusion (30s)
13. Q&A

### Key numbers

| Metric | Value |
|--------|-------|
| LSTM R² | 0.77 |
| Cold start reduction | 78% → 12% |
| Resource savings | 58% vs keep-alive |
| Best CLS | 0.25 (LSTM) |

---

## Pre-demo Checklist

```
□ Docker Desktop đang chạy
□ Kind cluster: kubectl get nodes (3 node Ready)
□ Port-forwards:
  □ OpenFaaS gateway: kubectl -n openfaas port-forward svc/gateway 8080:8080 &
  □ Grafana: kubectl -n mon port-forward svc/monitoring-grafana 3000:80 &
  □ Prometheus: kubectl -n mon port-forward svc/prometheus-operated 9090:9090 &
□ Functions: kubectl -n openfaas-fn get pods (3 function running)
□ Grafana dashboard: http://localhost:3000 (admin/admin)
□ Load images if Docker restarted:
  for fn in fn-light fn-medium fn-heavy; do
    kind load docker-image ${fn}:latest --name faas-demo
  done
```

---

## Tổng kết toàn bộ dự án

| Giai đoạn | Status | Lỗi đã fix |
|-----------|--------|------------|
| 0: Tools | ✅ | 1 |
| 1: Infra | ✅ | 11 |
| 2: Functions | ✅ | 4 |
| 3: Locust | ✅ | 0 |
| 4: Data | ✅ | 1 |
| 5: Features | ✅ | 0 |
| 6: LSTM | ✅ | 1 |
| 7: Baselines | ✅ | 1 |
| 8: Scheduler | ✅ | 1 |
| 9: Experiment | ✅ | 0 |
| 10: Demo/Report | ✅ | 0 |
| **TOTAL** | **✅** | **20 lỗi** |
