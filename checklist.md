# Checklist — Khôi phục số liệu thật + hoàn thiện report/demo

> **Mục tiêu**: Có số liệu thật cho từng workload pattern, không có số bịa
> **Bắt đầu**: 2026-06-27

---

## Bước 0: Cấp cứu hạ tầng (phát sinh giữa đường)

| # | Task | Trạng thái |
|---|------|-----------|
| 0.1 | Chẩn đoán + xoá cluster cũ (615 pod zombie, control-plane crash-loop) | ✅ |
| 0.2 | Dựng lại cluster, OpenFaaS, 3 hàm, Prometheus+Grafana | ✅ |
| 0.3 | Vá bug runaway-scaling: thêm MAX_WARM per-function + hard safety cap trong kubectl_scale() | ✅ |
| 0.4 | Khôi phục Grafana qua NodePort (không port-forward), dựng dashboard 3 panel riêng | ✅ |
| 0.5 | Sửa `gateway_function_invocation_started` không phải chỉ báo cold-start thật — đổi sang latency-threshold heuristic | ✅ |
| 0.6 | Sửa `locustfile_diurnal.py`/`locustfile_sparse.py` (dùng giờ thật / thiếu LoadTestShape — cả 2 đều làm sai workload pattern khi chạy qua run_experiment.py) | ✅ |

## Bước 1: Chạy experiment 5 strategy × 4 workload (đủ, không chỉ LSTM)

| # | Task | Trạng thái |
|---|------|-----------|
| 1.1 | Kiểm tra cluster, functions, Prometheus đang chạy | ✅ |
| 1.2 | Bổ sung nhánh arima/gboost vào run_experiment.py (`scheduler_baseline.py` mới) | ✅ |
| 1.3 | Chạy `run_experiment.py --all --duration 5` (background, ~110 phút) | ✅ (19/20 hợp lệ, xem 1.4) |
| 1.4 | Xác nhận đủ file `data/experiments/*.json` hợp lệ (avg_p95_ms != 0/NaN) | ✅ 20/20 — `lstm/periodic` không đo được ở 2 lần chạy 5 phút đầu (PeriodicShape luôn bắt đầu ở pha idle 10p, tất định không phải nhiễu); chạy lại riêng combo này 2026-06-29 với duration 20p mới lấy được 9/40 sample hợp lệ — lưu ý đây là combo duy nhất đo 20p, 4 strategy khác ở Periodic vẫn đo 5p như cũ |

## Bước 2: evaluate_results.py

| # | Task | Trạng thái |
|---|------|-----------|
| 2.1 | Đọc data thật per-(strategy,workload) từ JSON, loại file lỗi tự động | ✅ |
| 2.2 | compute_cls/plot_comparison/plot_cls_tradeoff khớp schema thật (trước đó là dead code) | ✅ |
| 2.3 | Chạy lại sau khi Bước 1 xong, xác nhận summary.csv/per_workload_results.csv đầy đủ | ✅ |

## Bước 3: Cập nhật report.tex

| # | Task | Trạng thái |
|---|------|-----------|
| 3.1 | Viết lại "Các công trình liên quan" dựa trên 3 PDF đã verify (bỏ Vahidinia/Chen chưa xác nhận đọc full text) | ✅ |
| 3.2 | Cập nhật công thức Cost-Aware Decision (per-function cap, câu chuyện bug runaway) | ✅ |
| 3.3 | Bổ sung Hạn chế: cold-start là heuristic, thời lượng test ngắn hơn chu kỳ bursty/periodic, bleed-through giữa combo | ✅ |
| 3.4 | Thêm bảng per-workload + 5-strategy với số thật | ✅ — đo lại cold-start fn-heavy đúng phương pháp (curl ngay sau force-delete, không sleep): 467ms cold / 7ms warm, thay số cũ 517/104ms không còn verify được |
| 3.5 | Compile report.tex không lỗi, không còn citation lỗi (đã tìm thấy + sửa 1 chỗ còn trích `vahidinia2023` đã xoá khỏi bibliography) | ✅ |

## Bước 4: Demo

| # | Task | Trạng thái |
|---|------|-----------|
| 4.1 | Kịch bản cold-start hợp nhất vào DEMO-RUNBOOK.md §3 (bỏ số liệu bịa, ghi rõ chỗ cần đo lại) | ✅ |
| 4.2 | Test sống `scripts/ui.py` trên cluster ổn định (sau Bước 1, không chạy song song để tránh nhiều scheduler tranh nhau) | ⬜ |
| 4.3 | Diễn tập demo đầy đủ, bấm giờ | ⬜ |

## Bước 5: Slide thuyết trình

| # | Task | Trạng thái |
|---|------|-----------|
| 5.1 | Khung 13-section dựa trên proposal.md, đánh dấu placeholder số liệu (`report/report-slides.md`) | ✅ |
| 5.2 | Điền số liệu thật, xoá hết placeholder | ⬜ |

---

Quy ước: ⬜ Pending | 🔵 In Progress | ✅ Done
