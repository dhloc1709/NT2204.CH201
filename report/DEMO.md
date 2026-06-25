# Kịch bản Demo (3 phút)

## Chuẩn bị trước demo

Mở sẵn 2 cửa sổ cạnh nhau:

| Trái: **Terminal** | Phải: **Trình duyệt** |
|---------------------|------------------------|
| Gõ lệnh | `http://localhost:3000` |

Trong trình duyệt, mở sẵn dashboard OpenFaaS:
```
http://localhost:3000/d/de2846aa-0074-4eae-9c34-1505259bd799/openfaas-serverless-dashboard
```
Login: `admin` / `admin`

---

## Phút 1: No-pre-warm — thấy cold start

```bash
# Scale fn-heavy về 0 (bắt chước idle lâu)
kubectl -n openfaas-fn scale deploy fn-heavy --replicas=0

# Gọi function → sẽ bị cold start
curl -w "\nTime: %{time_total}s\n" -d '{"size":100}' http://127.0.0.1:8080/function/fn-heavy
```

**Kết quả mong đợi:** `Time: ~1.0s` — chậm vì phải tạo container mới, khởi tạo Python, import torch.

**Bạn nói:** "Đây là cold start — mất ~1 giây vì container phải được tạo từ đầu."

---

## Phút 2: Keep-alive — latency thấp, tốn tài nguyên

```bash
# Scale lên 3 container warm
kubectl -n openfaas-fn scale deploy fn-heavy --replicas=3

# Đợi 5s cho pod ready rồi gọi
sleep 5
curl -w "\nTime: %{time_total}s\n" -d '{"size":100}' http://127.0.0.1:8080/function/fn-heavy
```

**Kết quả mong đợi:** `Time: ~0.02s` — nhanh vì container đã sẵn sàng.

**Bạn nói:** "Keep-alive giảm latency xuống ~20ms, nhưng 3 container chạy liên tục, lãng phí tài nguyên."

---

## Phút 3: LSTM — dự đoán và pre-warm thông minh

```bash
# Chạy scheduler 1 lần để xem dự đoán
cd scripts
../venv/bin/python3 scheduler.py --mode lstm --run-once
```

**Kết quả mong đợi:**
```
Predicted invocations (next 5min): 25000.0
Target warm containers: 30000 | CLS: 0.250
```

**Bạn nói:** "LSTM dự đoán trước số request, scale vừa đủ. Latency gần bằng keep-alive, nhưng tiết kiệm 58% tài nguyên."

---

---

# Hướng dẫn đọc Grafana Dashboard

## Mở dashboard

1. Vào `http://localhost:3000` → login `admin/admin`
2. Menu trái → **Dashboards** → chọn **OpenFaaS Serverless Dashboard**
3. Hoặc vào thẳng: `http://localhost:3000/d/de2846aa-0074-4eae-9c34-1505259bd799/openfaas-serverless-dashboard`

## Các panel và cách đọc

### Panel 1: Invocation Rate (biểu đồ đường)

```
Gateway Function Invocation Rate
├── Trục X: thời gian
├── Trục Y: số lần gọi / giây
└── Mỗi đường = 1 function (fn-light, fn-medium, fn-heavy)
```

**Cách đọc:** Đường càng cao = function càng được gọi nhiều. Khi demo no-pre-warm, đường sẽ thấp ở đầu (chưa có container) rồi tăng dần. Khi keep-alive, đường ổn định ngay từ đầu.

### Panel 2: Function Execution Time (biểu đồ cột hoặc heatmap)

```
Gateway Functions Seconds
├── Hiển thị thời gian thực thi của function
└── Phân biệt theo HTTP status code (200, 500...)
```

**Cách đọc:** Cột càng cao = function chạy càng lâu. Cold start sẽ thấy cột đầu tiên cao đột biến. Warm call thì cột thấp và đều.

### Panel 3: Service Count (biểu đồ đường)

```
Gateway Service Count
├── Số lượng container/replica đang chạy
└── Mỗi đường = 1 function
```

**Cách đọc:** Đây là panel quan trọng nhất cho demo.
- **No-pre-warm**: đường = 0 → 1 (vừa scale lên)
- **Keep-alive**: đường = 3 (luôn giữ 3 container)
- **LSTM**: đường thay đổi theo predicted count

### Panel 4: HTTP Status Codes

```
Tỉ lệ HTTP 200 vs 500 vs các lỗi khác
```

**Cách đọc:** Khi cold start xảy ra, có thể thấy 1-2 request đầu bị 500 (timeout) trước khi container kịp khởi tạo.

## Cách làm dashboard có dữ liệu để demo

Trước buổi demo 5 phút, chạy lệnh này để có data:

```bash
# Chạy workload nền 5 phút trước khi demo
locust -f locust/locustfile_bursty.py --headless \
  --host http://127.0.0.1:8080 --users 10 --spawn-rate 2 --run-time 300s &
```

Sau đó refresh Grafana, dashboard sẽ có dữ liệu.

## Mẹo khi demo

| Tình huống | Cách xử lý |
|------------|-----------|
| Dashboard trắng (no data) | Chạy workload 1-2 phút, refresh |
| Panel hiện "No data points" | Chọn time range **Last 5 minutes**, refresh |
| Prometheus datasource lỗi | Vào `localhost:3000` → menu trái → Connections → Data Sources → Prometheus → Save & Test |
| Cổng 3000 không vào được | Chạy lại: `kubectl --namespace mon port-forward svc/monitoring-grafana 3000:80 &` |
