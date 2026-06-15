# Top 3 Bài báo Cốt lõi & Dataset Recommendation

## Đề tài: Dự đoán và Pre-warm Container dựa trên LSTM nhằm Giảm Cold Start trong Serverless FaaS

---

# 📖 TOP 3 BÀI BÁO CẦN ĐỌC

---

## Bài báo #1: ACPM — Adaptive Container Provisioning Model

| Thuộc tính | Chi tiết |
|------------|----------|
| **Tên đầy đủ** | ACPM: Adaptive Container Provisioning Model to Mitigate Serverless Cold-Start |
| **Tác giả** | Anisha Kumari, Bibhudatta Sahoo |
| **Đơn vị** | National Institute of Technology (NIT) Rourkela, Ấn Độ |
| **Tạp chí** | *Cluster Computing* (Springer), Volume 27, pp. 1333–1360 |
| **Năm** | 2024 (online first: May 2023) |
| **DOI/Link** | https://link.springer.com/article/10.1007/s10586-023-04016-8 |
| **Impact Factor** | Cluster Computing IF ≈ 4.4 (Q1, CS: Information Systems) |

### Tại sao đây là paper #1 phải đọc?

> **Đây là paper gần nhất với đề tài của bạn.** Cùng dùng LSTM để dự đoán số lượng container cần pre-warm, cùng mục tiêu giảm cold start trong serverless.

### Tóm tắt phương pháp

ACPM là mô hình **2 pha**:

```
Phase 1: LSTM Prediction Engine
  ┌──────────────────────────────────┐
  │ Input: Historical invocation     │
  │        time-series data          │
  │        + current system state    │
  │         ↓                        │
  │ LSTM model → Predicted number    │
  │ of containers needed ahead       │
  │         ↓                        │
  │ Container Placement Module       │
  │ (quyết định worker node nào)     │
  └──────────────────────────────────┘

Phase 2: Sandbox Mechanism
  ┌──────────────────────────────────┐
  │ Gom nhóm các function tương tự   │
  │ vào cùng 1 container             │
  │ → Giảm số container cần tạo      │
  │ → Tận dụng shared runtime        │
  └──────────────────────────────────┘
```

### Điểm mạnh
- LSTM dự đoán **số lượng** (không chỉ thời điểm) — giống hướng của bạn
- Kết hợp thêm container placement → tối ưu được cả scheduling
- So sánh với 4 baselines: container-sharing, container-reuse, pre-warming, restore-based
- Kết quả: ACPM vượt trội hơn tất cả baseline về cold start latency

### Điểm yếu (gap để bạn khai thác)
- Không có cost-aware trade-off logic (α parameter của bạn → novelty)
- Không so sánh với ARIMA và XGBoost
- Chỉ đánh giá trên 1 workload pattern
- Không có implementation thực tế trên K8s/OpenFaaS
- Sandbox mechanism (phase 2) phức tạp, khó reproduce

### Những gì bạn nên trích dẫn
- Cách họ thiết kế LSTM architecture cho bài toán serverless
- Cách họ formulate bài toán dự đoán số container
- Kết quả của họ làm baseline để so sánh

---

## Bài báo #2: Mitigating Cold Start using RL + LSTM

| Thuộc tính | Chi tiết |
|------------|----------|
| **Tên đầy đủ** | Mitigating Cold Start Problem in Serverless Computing: A Reinforcement Learning Approach |
| **Tác giả** | Parichehr Vahidinia, Bahar Farahani, Fereidoon Shams Aliee |
| **Đơn vị** | Shahid Beheshti University, Tehran, Iran |
| **Tạp chí** | *IEEE Internet of Things Journal*, Vol. 10, Issue 5, pp. 3917–3927 |
| **Năm** | 2023 |
| **DOI/Link** | https://ieeexplore.ieee.org/document/9749611 |
| **Impact Factor** | IEEE IoT-J IF ≈ 10.6 (Q1, top-tier) |

### Tại sao đây là paper #2?

> **Paper này kết hợp RL + LSTM và thực nghiệm trên OpenWhisk thực tế** — cho thấy hướng hybrid prediction + decision making là khả thi và hiệu quả.

### Tóm tắt phương pháp

Mô hình **2-layer adaptive**:

```
Layer 1: RL-based Temporal Pattern Discovery
  ┌──────────────────────────────────┐
  │ RL agent học function invocation │
  │ time patterns từ historical data │
  │ → Quyết định KHI NÀO nên        │
  │   keep container warm           │
  │ → Output: warm windows           │
  └──────────────────────────────────┘

Layer 2: LSTM-based Quantity Prediction
  ┌──────────────────────────────────┐
  │ LSTM dự đoán thời gian giữa      │
  │ các lần invocation tiếp theo     │
  │ → Quyết định BAO NHIÊU container │
  │   cần pre-warm                   │
  └──────────────────────────────────┘
```

### Kết quả chính
| Metric | Cải thiện |
|--------|-----------|
| Memory consumption | ↓ 12.73% |
| Warm container execution | ↑ 22.65% |
| Cold start reduction | Significant |

### Điểm mạnh
- **Thực nghiệm trên OpenWhisk thực tế** — không simulation
- RL + LSTM là hướng đang hot, cho thấy sự kết hợp prediction + decision
- IEEE IoT-J là tạp chí Q1 uy tín → phương pháp được peer-review kỹ
- Có so sánh với multiple baselines
- Có phân tích sensitivity với các tham số khác nhau

### Điểm yếu (gap cho bạn)
- RL layer thêm overhead đáng kể khi training
- Chỉ test trên OpenWhisk, không có K8s integration
- Không so sánh LSTM với các ML model khác (ARIMA, XGBoost)
- Không có cost-aware tunable parameter như α của bạn

### Những gì bạn nên trích dẫn
- Cách họ kết hợp prediction (LSTM) + decision (RL) — bạn có thể lập luận rằng cost-aware logic của bạn đơn giản và hiệu quả hơn RL
- Cách họ setup thực nghiệm trên OpenWhisk
- Bảng kết quả để làm baseline so sánh

---

## Bài báo #3: LSTM-NB — Joint Optimization of Scheduling & Prewarming

| Thuộc tính | Chi tiết |
|------------|----------|
| **Tên đầy đủ** | Joint Optimization of Request Scheduling and Container Prewarming in Serverless Computing |
| **Tác giả** | Si Chen, Guanghui Li, Chenglong Dai, Wei Li (Jiangnan Univ.), Qinglin Zhao (Macau Univ.) |
| **Hội nghị** | *ICA3PP 2023* (23rd Intl. Conf. on Algorithms and Architectures for Parallel Processing), Springer LNCS |
| **Năm** | 2024 (proceedings published) |
| **DOI/Link** | https://link.springer.com/chapter/10.1007/978-981-97-0834-5_10 |
| **Rank** | CORE Rank B (hội nghị uy tín về hệ thống phân tán) |

### Tại sao đây là paper #3?

> **Paper này innovate ở chỗ dùng LSTM để dự đoán tham số cho phân phối Negative Binomial** (thay vì dự đoán trực tiếp invocation count) — một cách tiếp cận statistical + deep learning thông minh.

### Tóm tắt phương pháp

Hai thành phần chính:

```
1. CHAS — Consistent Hash Affinity Scheduling
   → Phân phối function request đến worker node
     dựa trên consistent hashing
   → Tăng reuse rate của warm container
   → Giảm ~10.5% cold start rate

2. LSTM-NB — LSTM + Negative Binomial Prediction
   ┌──────────────────────────────────────┐
   │ Thay vì dự đoán trực tiếp số lượng,   │
   │ LSTM dự đoán THAM SỐ (r, p) của      │
   │ phân phối Negative Binomial          │
   │                                      │
   │ Input: multi-function invocation     │
   │        time-series (joint learning)  │
   │   ↓                                  │
   │ LSTM → (r, p) → NB distribution      │
   │   ↓                                  │
   │ Sampling từ NB → quyết định warm     │
   │ hoặc evict container                 │
   │                                      │
   │ → Giảm ~20.1% cold start rate        │
   └──────────────────────────────────────┘
```

### Điểm mạnh
- **Joint learning trên nhiều function** — khai thác được correlation giữa các function
- LSTM → NB distribution: cách tiếp cận probabilistic → robust hơn với uncertainty
- Kết hợp scheduling + prewarming (joint optimization)
- Có implementation trên SimPy discrete-event simulation
- Phân tích chi tiết cold start rate breakdown

### Điểm yếu (gap cho bạn)
- **Chỉ simulation** — không triển khai trên K8s/OpenFaaS thực tế
- Negative Binomial assumption có thể không fit tất cả workload pattern
- Joint learning phức tạp, khó scale với số lượng function lớn
- Không có cost-aware trade-off

### Những gì bạn nên trích dẫn
- Joint optimization idea (scheduling + prewarming) — bạn có thể mention là future work
- LSTM-NB làm baseline probabilistic approach để so sánh
- Cách họ evaluate cold start rate → bạn có thể áp dụng tương tự

---

## 📊 So sánh 3 papers với đề tài của bạn

| Khía cạnh | ACPM (2024) | Vahidinia (2023) | LSTM-NB (2024) | **Đề tài của bạn** |
|-----------|-------------|------------------|----------------|---------------------|
| **Mô hình dự đoán** | LSTM | LSTM | LSTM → NB dist | **LSTM (PyTorch)** |
| **Decision logic** | Rule-based | RL (Q-learning) | Statistical (NB) | **Cost-aware α-tunable** |
| **So sánh ML models** | Không | Không | Không | **Có (ARIMA, XGBoost)** |
| **Workload patterns** | 1 pattern | 1-2 patterns | 1 pattern | **4 patterns** |
| **Function types** | 1 type | 1 type | 1 type | **3 types (light/med/heavy)** |
| **Nền tảng** | Simulation | OpenWhisk | SimPy simulation | **Kind + OpenFaaS (K8s thực)** |
| **Dataset** | Synthetic | Real traces | Synthetic | **Azure 2019 + self-generated** |
| **Cost-aware** | Không | Gián tiếp qua RL | Không | **Có (CLS metric)** |
| **Trade-off tuning** | Không | Không | Không | **α parameter** |

> **Novelty của bạn**: cost-aware logic + so sánh LSTM vs ARIMA vs XGBoost + 4 workload × 3 function types trên K8s thực tế — **chưa paper nào làm đủ bộ này**.

---

# 📊 DATASET RECOMMENDATION

## Dataset chính: Azure Functions Trace Dataset 2019

### Thông tin cơ bản

| Thuộc tính | Chi tiết |
|------------|----------|
| **Tên** | Azure Functions Trace Dataset 2019 |
| **Nguồn** | Microsoft Research / Microsoft Azure |
| **Thời gian** | 14 ngày liên tiếp (14/07 – 28/07/2019) |
| **Quy mô** | Hàng triệu invocation records từ production Azure Functions |
| **Download** | https://github.com/Azure/AzurePublicDataset/releases/download/dataset-functions-2019/azurefunctions_dataset2019_azurefunctions-dataset2019.tar.xz |
| **Documentation** | https://github.com/Azure/AzurePublicDataset/blob/master/AzureFunctionsDataset2019.md |
| **License** | CC-BY Attribution |
| **Paper gốc** | Shahrad et al., "Serverless in the Wild" — USENIX ATC 2020 |
| **Citation** | Yêu cầu cite paper "Serverless in the Wild" khi dùng dataset |

### Cấu trúc dataset (3 bộ file)

#### Bộ 1: Invocation Counts (14 files)
- `invocations_per_function_md.anon.d01.csv` → `d14.csv`
- **Cột**: `HashOwner, HashApp, HashFunction, Trigger, 1, 2, ..., 1440`
- 1440 cột số = invocation count mỗi phút trong 24h
- **Trigger types**: http, timer, event, queue, storage, orchestration, others

#### Bộ 2: Execution Duration (14 files)
- `function_durations_percentiles.anon.d01.csv` → `d14.csv`
- **Cột**: `HashOwner, HashApp, HashFunction, Average, Count, Minimum, Maximum, percentile_Average_0, percentile_Average_1, percentile_Average_25, percentile_Average_50, percentile_Average_75, percentile_Average_99, percentile_Average_100`
- Cho biết phân phối execution time (không bao gồm cold start)

#### Bộ 3: Memory Allocation (12 files)
- `app_memory_percentiles.anon.d01.csv` → `d12.csv`
- **Cột**: `HashOwner, HashApp, SampleCount, AverageAllocatedMb, AverageAllocatedMb_pct1, ..., AverageAllocatedMb_pct100`
- Cho biết phân phối memory usage

### Cách dùng dataset này cho đề tài

```python
# Ví dụ: Load và preprocess invocation counts

import pandas as pd
import numpy as np

# 1. Load 1 ngày dữ liệu
df = pd.read_csv('invocations_per_function_md.anon.d01.csv')

# 2. Aggregate tất cả function để có tổng invocation count theo phút
invocation_cols = [str(i) for i in range(1, 1441)]
total_invocations = df[invocation_cols].sum(axis=0)  # shape: (1440,)

# 3. Resample về 5-phút window để khớp với bài toán
ts_5min = total_invocations.values.reshape(-1, 5).sum(axis=1)  # shape: (288,)

# 4. Tạo features: lag, rolling stats, time features
# ...
```

### Ưu điểm
1. **Production data** — phản ánh pattern thực tế, không synthetic
2. **Trigger types đa dạng** — HTTP, timer, event, queue, storage, orchestration
3. **14 ngày liên tục** — đủ dài để capture weekly pattern
4. **Granularity 1 phút** — phù hợp với bài toán dự đoán 5 phút
5. **Đã được peer-review** (USENIX ATC 2020) và sử dụng rộng rãi trong cộng đồng

### Hạn chế & cách khắc phục

| Hạn chế | Giải pháp |
|---------|-----------|
| Không có cold start flag trực tiếp | Dùng heuristic: nếu invocation count > 0 sau khoảng idle > 5 phút → coi là cold start |
| Không có container-level metrics | Bổ sung bằng dữ liệu tự thu thập từ Kind + OpenFaaS |
| Data đã được hash/anonymize | Không ảnh hưởng — chỉ cần time-series pattern |
| Data từ 2019 (đã cũ) | Kết hợp với dữ liệu mới tự sinh từ Locust để capture pattern hiện đại hơn |

---

## Dataset bổ trợ: Tự sinh từ môi trường cục bộ

### Workload Generation với Locust

| Pattern | Mô tả | Tham số cụ thể |
|---------|-------|----------------|
| **Bursty** | Đột biến ngắn, ngắt quãng | idle 10p → burst 2p (100 req/s, spawn rate 20/s) → idle 10p → lặp |
| **Periodic** | Chu kỳ đều đặn | Mỗi 15p: ramp-up 30s → steady 50 req/s trong 5p → ramp-down 30s |
| **Diurnal** | Theo chu kỳ ngày đêm | 9h-18h: 80 req/s; 18h-22h: 30 req/s; 22h-9h: 10 req/s (scale factor ~8:1) |
| **Sparse** | Thưa thớt, ngẫu nhiên | Poisson process, λ = 5 req/phút, burst tối đa 15 req/phút |

### 3 Hàm Python

| Loại | Dependencies | Cold start ~ | Mô tả |
|------|-------------|-------------|-------|
| **Light** | `json`, `datetime` (stdlib only) | ~10ms | Echo function, xử lý JSON đơn giản |
| **Medium** | `numpy`, `pandas` | ~200ms | Xử lý DataFrame, tính thống kê |
| **Heavy** | `torch`, `transformers` | ~1s | Load BERT model nhỏ, inference 1 lần |

---

## Chiến lược huấn luyện với 2 nguồn dữ liệu

```
Azure Trace 2019 (production pattern)
        │
        ▼
┌──────────────────────────┐
│  Phase 1: Pre-training   │
│  - Train LSTM trên toàn  │
│    bộ 14 ngày Azure data │
│  - Học được pattern tổng │
│    quát từ production    │
│  - Save pre-trained      │
│    weights               │
└──────────┬───────────────┘
           │
           ▼
┌──────────────────────────┐
│  Phase 2: Fine-tuning    │
│  - Load pre-trained      │
│    weights               │
│  - Fine-tune trên dữ    │
│    liệu cục bộ (Kind +   │
│    OpenFaaS + Locust)    │
│  - Adapt model cho môi   │
│    trường cụ thể         │
└──────────────────────────┘

Train/Val/Test split (time-ordered, không shuffle):
  Train:  70% (đầu)
  Val:    15% (giữa)
  Test:   15% (cuối)
```

---

## Các dataset tham khảo thêm (nice-to-have, không bắt buộc)

| Dataset | Mô tả | Link |
|---------|-------|------|
| **Azure Functions Invocation Trace 2021** | Bản cập nhật hơn của Azure trace (2021), có per-invocation timestamps | https://github.com/Azure/AzurePublicDataset |
| **SeBS (Serverless Benchmarking Suite)** | Benchmark suite với nhiều workload chuẩn, có thể dùng để tạo trace | https://github.com/spcl/serverless-benchmarks |
| **FaaSLoad (2024)** | Công cụ sinh trace + thu thập metrics fine-grained, có thể dùng thay Locust nếu muốn chi tiết hơn | DROPS Dagstuhl |
| **Serverless Variance Dataset** | 65 serverless functions + performance data, 59 papers metadata | https://github.com/JinfengWenCode/Serverless_Variance |

---

## Tóm tắt: Dataset strategy cho đề tài

```
Azure Functions Trace 2019
  └── Pre-train LSTM (capture production pattern)
        │
        ▼
Kind + OpenFaaS + Locust (tự sinh)
  ├── Fine-tune LSTM (adapt to local environment)
  ├── Generate 4 workload patterns × 3 function types
  ├── Collect metrics: latency, cold start, resource usage
  └── Evaluate 5 strategies (no-warm, keep-alive, ARIMA, XGBoost, LSTM)
```

---

> 📅 **Last updated**: 2026-06-14
> 📝 **File kèm**: `proposal.md` — đề xuất tổng thể
