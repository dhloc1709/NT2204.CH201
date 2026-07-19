# CLAUDE.md — Dự án Cold Start LSTM Serverless

## Dự án

Đề tài thạc sĩ: **"Dự đoán và Pre-warm Container dựa trên LSTM nhằm Giảm Cold Start trong Nền tảng Serverless FaaS"**

## Quy tắc làm việc (QUAN TRỌNG NHẤT)

1. **Làm tuần tự từng task một** — không làm song song, không nhảy cóc
2. **Trước mỗi task**: giải thích ngắn gọn task đó làm gì, dùng công cụ/docs gì, kết quả mong đợi
3. **Sau mỗi task**: cập nhật trạng thái trong `checklist.md`
4. **Sau khi hoàn thành 1 bước (step)**: ghi lại TẤT CẢ các lệnh đã chạy (kể cả lệnh sai và lệnh sửa), lỗi gặp phải + nguyên nhân + cách fix vào file tương ứng trong thư mục `setup/`:
   - `setup/step0-tools.md` — cài công cụ (Docker, Kind, kubectl, Helm, faas-cli, Python, Locust)
   - `setup/step1-infra.md` — Kind cluster + OpenFaaS + Prometheus/Grafana + function test
   - `setup/step2-functions.md` — 3 hàm Python (Light/Medium/Heavy)
   - `setup/step3-locust.md` — Workload generator
   - `setup/step4-data.md` — Data collection & dataset
   - `setup/step5-features.md` — Feature engineering
   - `setup/step6-lstm.md` — Train LSTM model
   - `setup/step7-baselines.md` — Train ARIMA & XGBoost
   - `setup/step8-scheduler.md` — Scheduler service
   - `setup/step9-experiment.md` — Experiment & evaluation
   - `setup/step10-demo.md` — Demo & báo cáo
5. **Không trích dẫn số liệu/câu từ bài báo paywall nếu chưa đọc được full text** — nếu không qua được paywall, phải báo rõ là "chỉ đọc abstract", không claim là đã đọc.
6. **TUYỆT ĐỐI KHÔNG dùng mock/generate/fake data cho báo cáo** — tất cả số liệu trong báo cáo/slides phải từ data thật: (1) Azure Functions Trace 2019 đã tải, (2) local data thu thập thật từ Kind+Locust, (3) kết quả train thật từ LSTM/ARIMA/GBoost. Chỉ tham khảo số từ paper khi đã đọc full text.
6. **Luôn đọc `checklist.md` đầu tiên** để biết task nào đang Pending

## File quan trọng

| File | Vai trò |
|------|---------|
| `checklist.md` | Checklist ~50 task, 10 giai đoạn — **đọc đầu tiên mỗi session** |
| `proposal.md` | Đề xuất đề tài chi tiết |
| `top3-papers-and-datasets.md` | Top 3 bài báo + Dataset strategy |
| `setup/step*.md` | Recap từng bước: tất cả lệnh + lỗi + cách fix |
| `infra/` | File config hạ tầng (Kind, password, ...) |

## Hạ tầng

| Thành phần | Công nghệ |
|------------|-----------|
| Kubernetes | Kind (Kubernetes in Docker) |
| FaaS | OpenFaaS (helm chart) |
| Monitoring | Prometheus + Grafana (kube-prometheus-stack) |
| Load test | Locust |
| ML | PyTorch LSTM, statsmodels ARIMA, XGBoost |
| Dataset | Azure Functions Trace 2019 + tự sinh từ Locust |
| Scheduler | Python service (tự code) |
| Platform | macOS (Darwin), Docker Desktop |

## Quy trình thực hiện

0. Setup môi trường (Docker, Kind, kubectl, helm, faas-cli, Python, Locust)
1. Triển khai K8s + OpenFaaS + Prometheus/Grafana
2. Viết 3 hàm Python (Light ~10ms / Medium ~200ms / Heavy ~1s) + deploy
3. Viết Locust workload scripts (Bursty / Periodic / Diurnal / Sparse)
4. Data collection (Azure dataset + local traces từ Prometheus)
5. Feature engineering pipeline
6. Train LSTM model (PyTorch)
7. Train baselines (ARIMA, XGBoost)
8. Scheduler service (query Prometheus → LSTM inference → OpenFaaS scale API)
9. Experiment & evaluation (5 strategies × 4 workloads × 3 functions)
10. Demo & báo cáo (Grafana dashboard, slides, video backup)
