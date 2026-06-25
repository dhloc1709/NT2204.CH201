# Đề xuất Đề tài Thạc sĩ

## Dự đoán và Pre-warm Container dựa trên LSTM nhằm Giảm Cold Start trong Nền tảng Serverless FaaS

---

## 1. Thông tin chung

| Mục | Nội dung |
|-----|----------|
| **Hướng nghiên cứu** | Điện toán đám mây, Serverless Computing, Học máy ứng dụng |
| **Bài toán** | Giảm cold start latency trong nền tảng Serverless FaaS |
| **Phương pháp** | LSTM-based time-series prediction + Cost-aware pre-warm scheduler |
| **Thời lượng báo cáo** | 10–15 phút (thuyết trình + demo) |

---

## 2. Đặt vấn đề

Serverless Function-as-a-Service (FaaS) đã trở thành mô hình triển khai ứng dụng phổ biến trên cloud nhờ khả năng auto-scaling và mô hình pay-per-use. Tuy nhiên, **cold start** — độ trễ xảy ra khi một function được gọi sau thời gian idle và container cần được khởi tạo từ đầu — vẫn là rào cản chính, đặc biệt với các ứng dụng yêu cầu latency thấp.

Cold start latency dao động từ **~100ms (lightweight script)** đến **>1 giây (ML model với PyTorch/TensorFlow)**, gây ảnh hưởng nghiêm trọng đến UX và SLA.

Các chiến lược hiện tại:
- **Keep-alive pool**: giữ container luôn warm → giảm cold start nhưng **lãng phí tài nguyên ~85%**
- **Snapshot/restore** (AWS SnapStart): nhanh nhưng **không tương thích GPU/ML workload**
- **ML-based prediction**: hướng tiếp cận mới, dùng LSTM dự đoán invocation pattern để pre-warm **có chọn lọc** — đây là hướng đề tài này theo đuổi

### Research Questions

| ID | Câu hỏi |
|----|---------|
| **RQ1** | LSTM có dự đoán chính xác invocation count hơn ARIMA và XGBoost trên 4 workload pattern (bursty, periodic, diurnal, sparse) không? |
| **RQ2** | Chiến lược pre-warm dựa trên LSTM giảm cold start bao nhiêu % so với no-pre-warm và keep-alive? |
| **RQ3** | Trade-off giữa latency reduction và resource cost của từng chiến lược thay đổi như thế nào khi điều chỉnh α trong Cost-Latency Score? |

---

## 3. Hạ tầng & Công cụ

| Thành phần | Công nghệ | Mục đích |
|------------|-----------|----------|
| **Kubernetes** | Kind (Kubernetes in Docker) | Hạ tầng container cục bộ, không phụ thuộc cloud |
| **FaaS Platform** | OpenFaaS | Triển khai serverless functions |
| **Monitoring** | Prometheus + Grafana | Thu thập metrics (invocation count, latency, resource usage) |
| **Workload Generator** | Locust | Sinh 4 workload pattern |
| **ML Framework** | PyTorch | Huấn luyện và inference LSTM model |
| **Scheduler** | Python service (tự phát triển) | Vòng lặp: query → predict → scale |

---

## 4. Dataset

### 4.1. Dataset chính: Azure Functions Trace Dataset 2019

| Thuộc tính | Mô tả |
|------------|-------|
| **Nguồn** | Microsoft Research — Azure Functions production traces |
| **Quy mô** | Toàn bộ invocation trace của Azure Functions trong 2 tuần (14/07 – 28/07/2019) |
| **Số lượng** | Hàng triệu invocation records, hàng nghìn function apps |
| **Thuộc tính** | Timestamp, function ID, trigger type, duration, memory usage, cold start flag |
| **Tải về** | https://github.com/Azure/AzurePublicDataset/blob/master/AzureFunctionsDataset2019.md |
| **Giấy phép** | Publicly available for research |

**Cách sử dụng:**
- Pre-train LSTM model trên Azure trace (đảm bảo tính tổng quát)
- Fine-tune trên dữ liệu thực tế từ môi trường cục bộ (Kind + OpenFaaS + Locust)
- Feature alignment: ánh xạ các trường từ Azure trace sang features của model

### 4.2. Dataset bổ trợ: Tự sinh từ môi trường cục bộ

| Workload Pattern | Mô tả | Tham số |
|------------------|-------|---------|
| **Bursty** | Đột biến theo đợt ngắn | 10 phút idle → 2 phút burst (100 req/s) → lặp |
| **Periodic** | Chu kỳ đều đặn | Cứ mỗi 15 phút có 1 đợt 50 req/s trong 5 phút |
| **Diurnal** | Theo chu kỳ ngày đêm | Cao điểm 9h-18h, thấp điểm ban đêm (scale factor 5:1) |
| **Sparse** | Thưa thớt, ngẫu nhiên | Trung bình 5 req/phút, Poisson distribution |

### 4.3. Lý do chọn Azure Functions Trace Dataset 2019

1. **Production data**: phản ánh pattern thực tế, không phải synthetic
2. **Đa dạng trigger**: HTTP, timer, queue, event hub — đủ loại workload
3. **Cold start flag**: có sẵn flag đánh dấu cold start, dùng làm ground truth
4. **Đã được sử dụng rộng rãi**: nhiều papers top-tier dùng dataset này → dễ so sánh kết quả
5. **Public + miễn phí**: không cần xin quyền truy cập đặc biệt

---

## 5. Phương pháp

### 5.1. Feature Engineering Pipeline

```
Raw Prometheus metrics
        │
        ▼
┌────────────────────────────┐
│  Time features:            │
│  - hour (0-23)             │
│  - day_of_week (0-6)       │
│  - is_weekend (0/1)        │
├────────────────────────────┤
│  Lag features:             │
│  - lag_1, lag_2, ..., lag_12 (invocation count 5p, 10p, ..., 60p trước) │
├────────────────────────────┤
│  Rolling statistics:       │
│  - rolling_avg_5min        │
│  - rolling_avg_1h          │
│  - rolling_std_5min        │
├────────────────────────────┤
│  State features:           │
│  - idle_seconds            │
│  - current_warm_count      │
└────────────────────────────┘
        │
        ▼
  Window size = 12 (60 phút lịch sử)
  Features = 7 channels
  Output = invocation count trong 5 phút tiếp theo
```

### 5.2. LSTM Model Architecture

```
Input: (batch, 12, 7)
        │
┌───────▼────────────────────────┐
│  LSTM(64, return_sequences=True) │
│  Dropout(0.2)                   │
├────────────────────────────────┤
│  LSTM(32, return_sequences=False)│
│  Dropout(0.2)                   │
├────────────────────────────────┤
│  Dense(16) + ReLU              │
│  Dense(1)                       │  ← predicted invocation count
└────────────────────────────────┘

Loss: MSE
Optimizer: Adam (lr=1e-3, weight_decay=1e-5)
Batch size: 32
Epochs: 100 (early stopping patience=15)
Train/Val/Test: 70/15/15 (time-ordered split)
```

### 5.3. Cost-Aware Pre-warm Decision

```
Input: predicted_invocation_count (t+5min)
       current_warm_count
       α ∈ [0, 1]  (latency vs cost preference)

Algorithm:
  buffer = predicted × (1 + buffer_factor)
  if buffer > current_warm:
      scale_up(buffer - current_warm)
  elif current_warm > buffer × 1.5:  // over-provisioning threshold
      scale_down(current_warm - buffer)

Cost-Latency Score (CLS):
  CLS = α × norm(p95_latency) + (1-α) × norm(idle_resource_cost)
  CLS ∈ [0, 1], càng thấp càng tốt
```

### 5.4. Scheduler Service Loop

```python
while True:
    metrics = prometheus.query_range(window=60min, step=5min)
    features = feature_engineer(metrics)
    predicted = lstm_model.predict(features)
    decision = cost_aware_decision(predicted, current_warm, alpha)
    openfaas_api.scale(function_name, decision.target_count)
    sleep(60)  # chạy mỗi phút
```

---

## 6. Baseline & So sánh

### 6.1. Các chế độ đánh giá

| # | Strategy | Mô tả |
|---|----------|-------|
| 1 | **No-pre-warm** | Mỗi request tạo container mới → cold start mọi lúc |
| 2 | **Keep-alive** | Giữ N container luôn warm (N = max historical) |
| 3 | **ARIMA** | Dự đoán bằng ARIMA model (statsmodels) |
| 4 | **XGBoost** | Dự đoán bằng XGBoost regressor |
| 5 | **LSTM (ours)** | Dự đoán bằng LSTM + cost-aware decision |

### 6.2. Metrics

| Metric | Định nghĩa | Mục tiêu |
|--------|------------|----------|
| **Cold start rate (%)** | Tỉ lệ request gặp cold start | ↓ thấp |
| **p95 latency (ms)** | 95th percentile end-to-end latency | ↓ thấp |
| **Avg response time (ms)** | Thời gian phản hồi trung bình | ↓ thấp |
| **Idle resource cost (%)** | % CPU/Memory của container idle | ↓ thấp |
| **Cost-Latency Score** | α × latency + (1-α) × cost | ↓ thấp (α-tunable) |

---

## 7. Demo Plan (3 phút)

| Thời gian | Nội dung |
|-----------|----------|
| **0:00–1:00** | Chạy workload bursty với chế độ **no-pre-warm** → Grafana hiển thị cold start spike. So sánh trực quan với chế độ **keep-alive** → latency thấp nhưng resource cao |
| **1:00–2:00** | Chạy **LSTM-aware mode**: terminal hiển thị log prediction + scale-up. Khi burst đến, container đã sẵn sàng → latency gần flat, resource thấp hơn keep-alive |
| **2:00–3:00** | Dashboard tổng hợp: bảng so sánh 3 chế độ, biểu đồ Cost-Latency Score trên 4 workload, nhấn mạnh trade-off có thể điều chỉnh bằng α |

**Backup**: Video quay màn hình (dự phòng live demo fail) + Jupyter notebook kết quả evaluation

---

## 8. Kết quả kỳ vọng

- LSTM dự đoán chính xác hơn ARIMA và XGBoost trên bursty, diurnal, periodic workload (MAE thấp hơn 20–30%)
- Pre-warm dựa trên LSTM đạt p95 latency gần bằng keep-alive nhưng **tiết kiệm 40–60% tài nguyên**
- ARIMA có thể tốt hơn LSTM trên sparse workload (pattern đơn giản, ít nonlinearity) → insight thú vị
- Cost-Latency Score cho phép operator tùy chỉnh trade-off theo SLA thực tế

---

## 9. Đóng góp chính

1. **Cost-aware pre-warm decision logic** với α-tunable trade-off — chưa có paper nào làm
2. **So sánh trực tiếp LSTM vs ARIMA vs XGBoost** trên cùng hạ tầng, cùng workload — chưa paper nào làm đầy đủ
3. **Đánh giá trên 4 workload pattern × 3 function types** → toàn diện hơn các công trình trước (thường chỉ 1–2 pattern)
4. **Triển khai end-to-end trên K8s + OpenFaaS thực tế** — hầu hết papers hiện tại dùng simulation
5. **Toàn bộ chạy cục bộ**, reproducible — không phụ thuộc cloud, dễ kiểm chứng

---

## 10. Kế hoạch thực hiện (dự kiến)

| Tuần | Công việc |
|------|-----------|
| 1–2 | Setup Kind + OpenFaaS + Prometheus/Grafana. Viết 3 hàm Python (light/medium/heavy). Viết Locust workload scripts |
| 3–4 | Thu thập dữ liệu: chạy 4 workload × 3 function types. Tải & xử lý Azure Functions Trace Dataset 2019 |
| 5–6 | Feature engineering pipeline. Huấn luyện LSTM model. Train ARIMA & XGBoost baseline |
| 7–8 | Phát triển Scheduler Service. Tích hợp vòng lặp query → predict → scale |
| 9–10 | Chạy experiment: 5 strategies × 4 workloads × 3 functions. Thu thập metrics |
| 11–12 | Phân tích kết quả, vẽ biểu đồ, viết báo cáo. Chuẩn bị demo & slides |

---

## 11. Tài liệu tham khảo chính (Top 3)

Xem chi tiết ở mục bên dưới: **3 bài báo cốt lõi cần đọc**.

---

## 12. Cấu trúc dự kiến của Báo cáo / Slides (10–15 phút)

| # | Nội dung | Thời lượng |
|---|----------|------------|
| 1 | Title & Giới thiệu | 30s |
| 2 | Problem & Motivation (cold start, 3 mức độ, 4 workload) | 1.5p |
| 3 | Problem Statement & Research Questions | 1p |
| 4 | System Architecture (Kind, OpenFaaS, Prometheus, Scheduler) | 1.5p |
| 5 | Data Pipeline & Feature Engineering | 1p |
| 6 | LSTM Model Design | 1p |
| 7 | Cost-Aware Pre-warm Decision Logic | 1p |
| 8 | Experimental Setup (5 strategies, 4 workloads, 3 functions) | 1p |
| 9 | **Demo** (Grafana dashboard live) | 3p |
| 10 | Quantitative Results | 1p |
| 11 | Related Work Comparison | 1p |
| 12 | Conclusion & Future Work | 30s |
| 13 | Q&A | còn lại |

---

> 📅 **Last updated**: 2026-06-14
> 📝 **Status**: Draft — chờ review
