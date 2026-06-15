1.  Đề tài: Dự đoán và pre-warm container dựa trên LSTM nhằm giảm cold start trong nền tảng Serverless FaaS

---

2. Tóm tắt nội dung thực hiện dự kiến

- Triển khai hạ tầng serverless cục bộ bằng Kind (Kubernetes) và OpenFaaS, kết hợp Prometheus + Grafana để thu thập metrics invocation count, container start time, latency và resource usage.
- Phát triển 3 hàm Python có mức độ cold start khác nhau (light ~10ms / medium ~200ms / heavy ~1s) và dùng Locust để tạo 4 mẫu workload: bursty, periodic, diurnal, sparse.
- Xây dựng pipeline feature engineering từ dữ liệu Prometheus (hour, day_of_week, idle_seconds, rolling_avg_5min, rolling_avg_1h), kết hợp Azure Functions Trace Dataset 2019 để huấn luyện mô hình.
- Huấn luyện mô hình LSTM (PyTorch) dự đoán số lượng invocation trong 5 phút tiếp theo, áp dụng cost-aware decision logic cho phép điều chỉnh trade-off giữa latency và resource cost.
- Phát triển Scheduler Service tự động hóa vòng lặp: query Prometheus → LSTM inference → gọi OpenFaaS scale API, sau đó so sánh với 4 baseline (no-pre-warm, keep-alive, ARIMA, XGBoost).

---

3. Tóm tắt kết quả dự kiến

- Tính năng: Scheduler tự động dự đoán lưu lượng và pre-warm container trước khi request đến, giảm cold start mà vẫn tiết kiệm tài nguyên hơn so với chiến lược keep-alive.
- Kịch bản demo: Grafana dashboard hiển thị real-time các chỉ số latency, cold start frequency và resource usage khi chạy luân phiên 4 workload pattern qua 3 chế độ (no-pre-warm, keep-alive, LSTM-aware), cho thấy trực quan sự khác biệt giữa các chế độ.
- Đánh giá định lượng: Đo lường cold start reduction, p95 latency, idle resource cost trên từng chế độ và từng workload pattern; phân tích trade-off giữa latency và cost bằng Cost-Latency Score.
- So sánh: Đối chiếu hiệu quả của LSTM với ARIMA, XGBoost và các chiến lược cơ bản (no-pre-warm, keep-alive) trên cả 4 workload pattern.
- Đầu ra: Mã nguồn, báo cáo đánh giá và dashboard giám sát, toàn bộ chạy trên môi trường cục bộ không phụ thuộc cloud.

Form_Responses

1.  Đề tài: Dự đoán và pre-warm container dựa trên LSTM nhằm giảm cold start trong nền tảng Serverless FaaS

---

2. Tóm tắt nội dung thực hiện dự kiến

- Triển khai hạ tầng serverless cục bộ bằng Kind (Kubernetes) và OpenFaaS, kết hợp Prometheus + Grafana để thu thập metrics invocation count, container start time, latency và resource usage.
- Phát triển 3 hàm Python có mức độ cold start khác nhau (light ~10ms / medium ~200ms / heavy ~1s) và dùng Locust để tạo 4 mẫu workload: bursty, periodic, diurnal, sparse.
- Xây dựng pipeline feature engineering từ dữ liệu Prometheus (hour, day_of_week, idle_seconds, rolling_avg_5min, rolling_avg_1h), kết hợp Azure Functions Trace Dataset 2019 để huấn luyện mô hình.
- Huấn luyện mô hình LSTM (PyTorch) dự đoán số lượng invocation trong 5 phút tiếp theo, áp dụng cost-aware decision logic cho phép điều chỉnh trade-off giữa latency và resource cost.
- Phát triển Scheduler Service tự động hóa vòng lặp: query Prometheus → LSTM inference → gọi OpenFaaS scale API, sau đó so sánh với 4 baseline (no-pre-warm, keep-alive, ARIMA, XGBoost).

---

3. Tóm tắt kết quả dự kiến

- Tính năng: Scheduler tự động dự đoán lưu lượng và pre-warm container trước khi request đến, giảm cold start mà vẫn tiết kiệm tài nguyên hơn so với chiến lược keep-alive.
- Kịch bản demo: Grafana dashboard hiển thị real-time các chỉ số latency, cold start frequency và resource usage khi chạy luân phiên 4 workload pattern qua 3 chế độ (no-pre-warm, keep-alive, LSTM-aware), cho thấy trực quan sự khác biệt giữa các chế độ.
- Đánh giá định lượng: Đo lường cold start reduction, p95 latency, idle resource cost trên từng chế độ và từng workload pattern; phân tích trade-off giữa latency và cost bằng Cost-Latency Score.
- So sánh: Đối chiếu hiệu quả của LSTM với ARIMA, XGBoost và các chiến lược cơ bản (no-pre-warm, keep-alive) trên cả 4 workload pattern.
- Đầu ra: Mã nguồn, báo cáo đánh giá và dashboard giám sát, toàn bộ chạy trên môi trường cục bộ không phụ thuộc cloud.
