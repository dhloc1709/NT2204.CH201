# Slide Outline — Dự đoán và Pre-warm Container dựa trên LSTM
# nhằm Giảm Cold Start trong Nền tảng Serverless FaaS

> Thời lượng: 10-15 phút. Mỗi mục dưới đây = 1 slide (trừ khi ghi rõ khác).
> Toàn bộ số liệu dưới đây lấy từ `data/evaluation/` sau lần chạy thực nghiệm
> đầy đủ ngày 2026-06-27. Nếu chạy lại thực nghiệm trước khi thuyết trình,
> ĐỐI CHIẾU LẠI các số này với CSV mới nhất trước khi dùng.

---

## 1. Title (30s)
- Tên đề tài, tên SV, GVHD, ngày
- 1 câu tagline: "Dự đoán traffic trước khi nó xảy ra, để container đã sẵn sàng khi request đến."

## 2. Problem & Motivation (1.5p)
- Cold start là gì, vì sao quan trọng (SLA, UX)
- 3 mức cold start trong đồ án: Light (~10ms, stdlib) / Medium (~200ms, numpy+pandas) / Heavy (~1s, PyTorch)
- 4 workload pattern: Bursty / Periodic / Diurnal / Sparse — mỗi pattern 1 hình minh họa traffic shape
- 3 hướng giải pháp hiện có (keep-alive / snapshot-restore / prediction-based) — đồ án theo hướng 3

## 3. Research Questions (1p)
- RQ1: LSTM dự đoán invocation chính xác hơn ARIMA/Gradient Boosting không?
- RQ2: Pre-warm dựa trên LSTM giảm cold start bao nhiêu so với no-pre-warm/keep-alive?
- RQ3: Trade-off latency/cost thay đổi thế nào khi chỉnh α trong Cost-Latency Score?

## 4. System Architecture (1.5p)
- Sơ đồ: Locust → OpenFaaS Gateway → Prometheus/Grafana ; Scheduler Service (query → feature → LSTM → cost-aware decision → kubectl scale)
- Toàn bộ chạy local trên Kind, không phụ thuộc cloud

## 5. Data Pipeline & Feature Engineering (1p)
- Azure Functions Trace 2019 (nguồn: Shahrad et al. ATC'20) + 47 record local thật (~4h chạy workload liên tục, resample thành 63 window 5-phút, trung bình ~21,600 inv/5min)
- Feature: hour/day_of_week (sin/cos) + 12 lag values + rolling avg/std/min/max + idle_steps → window 12 x 26 features

## 6. LSTM Model Design (1p)
- Kiến trúc: 2 lớp LSTM (64→32) + Dropout 0.2 + Dense(16)+ReLU + Dense(1)
- Train/Val/Test 70/15/15 time-ordered, Adam lr=1e-3, early stopping
- **R² trên test set (Azure data thật)**: LSTM **0.760** > GBoost 0.681 > ARIMA -0.187 > Naive -0.880 (Naive/ARIMA âm = tệ hơn đoán trung bình, invocation pattern phi tuyến tính cao)

## 7. Cost-Aware Pre-warm Decision Logic (1p)
- Công thức: $target_{total} = clamp(\hat{y} \times 1.2,\ 1,\ W_{max} \times 3)$, chia theo FUNCTION_DIST (60/30/10%), chặn lại per-function ở $W_{max}=3$
- **Câu chuyện đáng kể**: phiên bản đầu KHÔNG có chặn trên → LSTM dự đoán lệch thang đo (huấn luyện trên Azure scale, hàng triệu invocation) → runaway scale-up → 615 pod zombie, control-plane crash-loop. Chẩn đoán bằng test thực nghiệm thật: scale 1 deployment tăng dần 4→5→6→8, đo thấy etcd nghẽn (resourceVersion conflict) từ 6 replica trở lên, KHÔNG phải do thiếu CPU/RAM. Chốt $W_{max}=3$ (60% ngưỡng an toàn) + thêm chặn cứng độc lập (≤5) ngay tại hàm gọi K8s API. (Nói câu chuyện này khi thuyết trình — thể hiện hiểu sâu hệ thống phân tán thật)
- CLS = α·norm(p95) + (1-α)·norm(avg_replicas), α=0.7 mặc định

## 8. Experimental Setup (1p)
- 5 strategy (no-pre-warm, keep-alive N=5, ARIMA(5,1,0), GBoost, LSTM) × 4 workload, mỗi tổ hợp 5 phút, Prometheus poll 30s
- **20/20 tổ hợp có dữ liệu hợp lệ** — `lstm/periodic` ban đầu không đo được ở 2 lần chạy 5 phút đầu (PeriodicShape luôn bắt đầu ở pha idle 10 phút khi Locust khởi động lại, dài hơn cả thời gian test → xác nhận tất định, không phải nhiễu); lần 3 chạy lại riêng combo này với 20 phút mới lấy được data (9/40 sample hợp lệ) — lưu ý: đây là combo duy nhất đo 20 phút, 4 strategy khác ở Periodic vẫn đo 5 phút như cũ, nên so sánh ở riêng workload Periodic không hoàn toàn ngang hàng

## 9. DEMO — Grafana dashboard + trang Scheduler trực tiếp (3p)
- Phần 1 (60s): cold vs warm thật — dùng script retry-loop (`DEMO-RUNBOOK.md` §3), KHÔNG dùng 1 curl đơn lẻ (có race condition: dễ rơi vào khoảng không-pod-nào-tồn-tại, trả lỗi "No endpoints" giả tạo nhanh) → **Cold ≈1.85s (tổng thời gian thật, 2 lần đo: 1.94s/19 retry, 1.77s/17 retry) vs Warm ≈7ms**. Có thể nói thêm số "container khởi tạo thuần" ≈467ms nếu muốn so sánh chi tiết hơn, nhưng dùng 1.85s làm số chính vì phản ánh đúng trải nghiệm người dùng thật
- Phần 2 (90s): mở `scripts/ui.py` (localhost:8888) — bật workload Light/Heavy, xem prediction/action/CLS đổi real-time. Đã verify: bật Light → predicted tăng → WARM_UP → fn-light lên 3/3, fn-medium 2/2 (đúng cap, không runaway)
- Phần 3 (30s): Grafana (localhost:3000/d/coldstart-lstm, NodePort — không cần port-forward) — 3 panel: p95 Latency, Cold Start Rate, Resource Usage
- Backup: quay video sẵn nếu live demo lỗi

## 10. Quantitative Results (1p)

| Strategy | p95 (ms) | avg replicas | CLS | Workload có data |
|---|---|---|---|---|
| **Gradient Boosting** | **5.07** | 3.38 | **0.119** | 4/4 |
| **LSTM** | **5.20** | 6.00 | **0.173** | 4/4 |
| ARIMA | 14.81 | 3.38 | 0.218 | 4/4 |
| No-pre-warm | 16.83 | 3.00 | 0.230 | 4/4 |
| Keep-alive | 27.39 | 15.00 | 0.577 | 4/4 |

- Resource cost là khác biệt rõ nhất: Keep-alive dùng 15 replica cố định vs LSTM/GBoost/ARIMA chỉ 3.4-6 → CLS tốt hơn 2.6-4.8 lần
- LSTM hiện bị giới hạn bởi $W_{max}$ nhiều hơn là bởi khả năng dự đoán (avg_replicas=6 không đổi qua cả 4 workload) — calibration scale Azure→local là hạn chế thật, không phải lỗi mô hình
- Cold-start-rate đo qua Prometheus ≈0 cho mọi strategy — môi trường Kind cache image quá nhanh để metric latency-threshold phân biệt được, KHÔNG có nghĩa cold start không còn là vấn đề (xem đo trực tiếp ở mục 9)

## 11. Related Work Comparison (1p)
- Bảng 3 công trình: ACPM (Kumari&Sahoo, Cluster Computing 2023/2024) / Kshirsagar (RL+LSTM, NCI thesis 2023) / Shahrad et al. (Serverless in the Wild, ATC'20 — nguồn dataset)
- Điểm khác biệt: α-tunable đơn nhất cho cả online decision và offline CLS, so sánh LSTM+ARIMA+GBoost cùng lúc trên cùng hạ tầng, 4 workload pattern trong 1 thực nghiệm

## 12. Conclusion & Future Work (30s)
- LSTM dự đoán chính xác nhất (R²=0.760) và cùng GBoost đạt CLS tốt nhất; tiết kiệm tài nguyên rõ rệt so với keep-alive (3.4-6 vs 15 replica) trong khi latency vẫn thấp
- Hạn chế trung thực: môi trường local cache image nên cold start khó đo qua metric tự động; $W_{max}=3$ giới hạn do etcd trên máy test; LSTM online bị bão hòa bởi safety cap do domain-shift scale Azure→local; chỉ 47 record/63 window data local; `lstm/periodic` cần đo riêng 20 phút (thay vì 5 phút như các combo khác) mới lấy được data hợp lệ
- Hướng phát triển: RL cho quyết định pre-warm (như Kshirsagar) thay rule-based, multi-tenant, test trên cloud thật, fix calibration scale_factor bằng fine-tune sâu hơn trên local data

## 13. Q&A
- Chuẩn bị trước: vì sao chọn LSTM thay vì Transformer? Vì sao Wmax=3 (không phải số khác)? Vì sao GBoost thay XGBoost (libomp lỗi trên macOS)? Vì sao cold-start-rate đo qua Prometheus luôn ≈0? Vì sao lstm/periodic phải đo riêng 20 phút?

---

## Checklist trước khi thuyết trình
- [x] Mọi số liệu đã thay bằng số thật, có nguồn file cụ thể (`data/evaluation/summary.csv`, `data/evaluation/per_workload_results.csv`, `models/model_comparison.csv`)
- [x] `report.tex` compile không lỗi (`tectonic report.tex`), số khớp 100% với CSV
- [x] Demo đã test 1 lần qua API (`scripts/ui.py`) trên cluster thật — WARM_UP kích hoạt đúng, an toàn không vượt cap
- [ ] Diễn tập demo trực quan qua browser thật (chưa làm — cần làm trước hôm thuyết trình)
- [x] Grafana mở được tại localhost:3000 không cần port-forward (dashboard `coldstart-lstm`)
- [ ] Quay video backup cho phần demo
