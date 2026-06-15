# Checklist — Dự đoán & Pre-warm Container với LSTM giảm Cold Start

> **Cập nhật lần cuối**: 2026-06-14
> **Trạng thái tổng thể**: 🟢 Giai đoạn 0-1 hoàn tất — hạ tầng đã sẵn sàng, tiếp theo: phát triển hàm

---

## Giai đoạn 0: Chuẩn bị môi trường (Setup)

| # | Task | Trạng thái | Ghi chú |
|---|------|------------|---------|
| 0.1 | Kiểm tra Docker đã cài đặt và running | ✅ Done | Docker CLI v29.1.2 + Docker Desktop đang chạy |
| 0.2 | Cài đặt Kind (Kubernetes in Docker) | ✅ Done | kind v0.32.0 (darwin/arm64) |
| 0.3 | Cài đặt kubectl | ✅ Done | kubectl v1.36.2 (brew) |
| 0.4 | Cài đặt helm | ✅ Done | Helm v4.2.1 |
| 0.5 | Cài đặt faas-cli | ✅ Done | faas-cli v0.18.8 |
| 0.6 | Cài đặt Python 3.10+ và virtualenv | ✅ Done | Python 3.14.0 |
| 0.7 | Cài đặt Locust (load testing) | ✅ Done | Locust v2.34.0 |

## Giai đoạn 1: Triển khai hạ tầng Serverless

| # | Task | Trạng thái | Ghi chú |
|---|------|------------|---------|
| 1.1 | Tạo Kind cluster `faas-demo` | ✅ Done | 3 node Ready (K8s v1.36.1), config: `infra/kind-config.yaml` |
| 1.2 | Cài OpenFaaS lên Kind cluster | ✅ Done | Helm chart, gateway NodePort 32080, password: `infra/openfaas-password.txt` |
| 1.3 | Deploy function test đơn giản | ✅ Done | `figlet` deployed from store |
| 1.4 | Gọi thử function → xác nhận hoạt động | ✅ Done | `echo "Hello FaaS"` → ASCII art OK |
| 1.5 | Cài Prometheus + Grafana lên cluster | ✅ Done | namespace `mon`, Grafana:3000, admin/admin. 4 lỗi đã fix: admission webhook timeout, tls secret, image pull, namespace stuck |
| 1.6 | Cấu hình Prometheus scrape OpenFaaS metrics | ✅ Done | ServiceMonitor `openfaas-gateway`, port 8082, target UP |
| 1.7 | Import Grafana dashboard cho OpenFaaS | ✅ Done | Dashboard ID 3434 "OpenFaaS Serverless Dashboard", URL: `/d/de2846aa.../` |

## Giai đoạn 2: Phát triển hàm Serverless (3 mức cold start)

| # | Task | Trạng thái | Ghi chú |
|---|------|------------|---------|
| 2.1 | Viết hàm Light (~10ms cold start) | ⬜ Pending | Python stdlib only |
| 2.2 | Viết hàm Medium (~200ms cold start) | ⬜ Pending | numpy + pandas |
| 2.3 | Viết hàm Heavy (~1s cold start) | ⬜ Pending | torch |
| 2.4 | Build Docker images cho 3 hàm | ⬜ Pending | |
| 2.5 | Deploy 3 hàm lên OpenFaaS | ⬜ Pending | |
| 2.6 | Kiểm tra cold start latency từng hàm | ⬜ Pending | Đo thủ công |

## Giai đoạn 3: Workload Generator (Locust)

| # | Task | Trạng thái | Ghi chú |
|---|------|------------|---------|
| 3.1 | Viết Locust script cho Bursty workload | ⬜ Pending | |
| 3.2 | Viết Locust script cho Periodic workload | ⬜ Pending | |
| 3.3 | Viết Locust script cho Diurnal workload | ⬜ Pending | |
| 3.4 | Viết Locust script cho Sparse workload | ⬜ Pending | |
| 3.5 | Chạy thử từng workload → verify metrics lên Prometheus | ⬜ Pending | |

## Giai đoạn 4: Data Collection & Dataset

| # | Task | Trạng thái | Ghi chú |
|---|------|------------|---------|
| 4.1 | Tải Azure Functions Trace Dataset 2019 | ⬜ Pending | |
| 4.2 | Viết script parse và preprocess Azure dataset | ⬜ Pending | |
| 4.3 | Chạy workload thu thập dữ liệu từ môi trường cục bộ | ⬜ Pending | Mỗi workload × 1h |
| 4.4 | Viết script query Prometheus API để lấy metrics | ⬜ Pending | |
| 4.5 | Merge 2 nguồn data (Azure + local) | ⬜ Pending | |

## Giai đoạn 5: Feature Engineering Pipeline

| # | Task | Trạng thái | Ghi chú |
|---|------|------------|---------|
| 5.1 | Xây dựng time-based features (hour, day_of_week, ...) | ⬜ Pending | |
| 5.2 | Xây dựng lag features (lag_1 đến lag_12) | ⬜ Pending | |
| 5.3 | Xây dựng rolling statistics (avg, std) | ⬜ Pending | |
| 5.4 | Xây dựng state features (idle_seconds, warm_count) | ⬜ Pending | |
| 5.5 | Chuẩn hóa & train/val/test split | ⬜ Pending | |

## Giai đoạn 6: Huấn luyện LSTM Model

| # | Task | Trạng thái | Ghi chú |
|---|------|------------|---------|
| 6.1 | Implement LSTM model trong PyTorch | ⬜ Pending | |
| 6.2 | Pre-train trên Azure dataset | ⬜ Pending | |
| 6.3 | Fine-tune trên local dataset | ⬜ Pending | |
| 6.4 | Đánh giá model (MAE, RMSE, R²) | ⬜ Pending | |
| 6.5 | Lưu model checkpoint | ⬜ Pending | |

## Giai đoạn 7: Huấn luyện Baseline Models

| # | Task | Trạng thái | Ghi chú |
|---|------|------------|---------|
| 7.1 | Implement ARIMA baseline (statsmodels) | ⬜ Pending | |
| 7.2 | Implement XGBoost baseline | ⬜ Pending | |
| 7.3 | So sánh MAE/RMSE của LSTM vs ARIMA vs XGBoost | ⬜ Pending | |

## Giai đoạn 8: Scheduler Service

| # | Task | Trạng thái | Ghi chú |
|---|------|------------|---------|
| 8.1 | Viết Cost-Aware Decision Logic (α-tunable) | ⬜ Pending | |
| 8.2 | Viết Prometheus query module | ⬜ Pending | |
| 8.3 | Viết OpenFaaS scale API client | ⬜ Pending | |
| 8.4 | Tích hợp vòng lặp: query → predict → scale | ⬜ Pending | |
| 8.5 | Thêm logging & dry-run mode | ⬜ Pending | |

## Giai đoạn 9: Experiment & Evaluation

| # | Task | Trạng thái | Ghi chú |
|---|------|------------|---------|
| 9.1 | Chạy experiment: No-pre-warm mode | ⬜ Pending | 4 workload × 3 function |
| 9.2 | Chạy experiment: Keep-alive mode | ⬜ Pending | |
| 9.3 | Chạy experiment: ARIMA mode | ⬜ Pending | |
| 9.4 | Chạy experiment: XGBoost mode | ⬜ Pending | |
| 9.5 | Chạy experiment: LSTM mode (α sweep) | ⬜ Pending | α = 0.3, 0.5, 0.7, 0.9 |
| 9.6 | Tổng hợp kết quả → bảng & biểu đồ | ⬜ Pending | |

## Giai đoạn 10: Demo & Báo cáo

| # | Task | Trạng thái | Ghi chú |
|---|------|------------|---------|
| 10.1 | Thiết kế Grafana dashboard tổng hợp | ⬜ Pending | |
| 10.2 | Chuẩn bị demo script (3 chế độ) | ⬜ Pending | |
| 10.3 | Quay video demo backup | ⬜ Pending | |
| 10.4 | Viết báo cáo / slides | ⬜ Pending | |
| 10.5 | Tạo GitHub repo + README | ⬜ Pending | |

---

## Quy ước

- ⬜ Pending — chưa bắt đầu
- 🔵 In Progress — đang làm
- ✅ Done — hoàn thành
- ❌ Blocked — bị chặn (ghi rõ lý do)
