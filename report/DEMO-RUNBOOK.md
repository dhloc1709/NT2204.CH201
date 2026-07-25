# DEMO RUNBOOK — LSTM Pre-warm (Grafana Cách A)

> Một file duy nhất: **setup → chạy → refresh data → tắt/mở lại → xử lý lỗi**.
> Máy đã cài sẵn Kind + OpenFaaS + monitoring; không cần dựng lại từ đầu.
> **Thư mục gốc: `~/Coding/NT2204.CH201`** (mọi lệnh chạy từ đây trừ khi ghi khác).

---

## 0. TL;DR — 3 việc

**Terminal 1 — SCHEDULER:**
```bash
cd ~/Coding/NT2204.CH201/scripts
pkill -f scheduler.py 2>/dev/null; sleep 1
../venv/bin/python3 scheduler.py --mode lstm --interval 30 --scale-factor 0.0001 --fast --export-metrics
```

**Terminal 2 — LOCUST:**
```bash
cd ~/Coding/NT2204.CH201
~/Library/Python/3.9/bin/locust -f locust/locustfile_diurnal.py --headless \
  --host http://localhost:8080 --users 80 --spawn-rate 5 --run-time 15m
```

**Xem:** http://localhost:3000/d/lstm-prediction-demo (admin/admin) → góc phải chọn **Last 15 minutes**, refresh **5s**.

> **Nguyên tắc vàng:** scheduler mở **TRƯỚC** / đóng **SAU**; locust mở **SAU** / đóng **TRƯỚC**.
> Tắt bằng **`Ctrl-C`**, KHÔNG bấm nút X đóng cửa sổ (để lại process mồ côi giữ port).

---

## 1. Chuẩn bị (1 lần mỗi khi bật máy)

**1.1 Bật Docker Desktop** → cluster Kind `faas-demo` tự sống lại (~1–2 phút):
```bash
open -a Docker
```

**1.2 Kiểm tra cluster + hàm chạy:**
```bash
kubectl -n openfaas-fn get deploy      # thấy fn-light / fn-medium / fn-heavy = OK
```

**1.3 Kiểm tra Grafana/Prometheus sống:**
```bash
curl -s -o /dev/null -w "Grafana %{http_code}\n"    http://localhost:3000/api/health
curl -s -o /dev/null -w "Prometheus %{http_code}\n" http://localhost:9090/-/ready
```

**1.4 (Nếu dashboard biến mất)** — Grafana KHÔNG bật persistence, pod restart là mất dashboard. Import lại:
```bash
cd ~/Coding/NT2204.CH201
./venv/bin/python3 - <<'PY'
import json, requests
d = json.load(open('infra/grafana-dashboard-prediction.json'))
d.pop('__inputs', None); d.pop('__requires', None)
d = json.loads(json.dumps(d).replace('${DS_PROMETHEUS}', 'prometheus')); d['id'] = None
r = requests.post('http://localhost:3000/api/dashboards/db',
    json={'dashboard': d, 'overwrite': True}, auth=('admin','admin'))
print(r.status_code, r.json().get('url'))
PY
```

**1.5 (Tuỳ chọn) reset pod về mốc sạch 1/1/1** để lát nhìn nó leo 3→6 cho đẹp:
```bash
kubectl -n openfaas-fn scale deploy --all --replicas=1
```

---

## 2. Chạy demo — 2 terminal

### Terminal 1 — SCHEDULER (não: dự đoán + scale + cấp data cổng `:9200`)
```bash
cd ~/Coding/NT2204.CH201/scripts
pkill -f scheduler.py 2>/dev/null; sleep 1     # dọn scheduler cũ, tránh kẹt port :9200
../venv/bin/python3 scheduler.py --mode lstm --interval 30 --scale-factor 0.0001 --fast --export-metrics
```
Chờ log: `Prometheus exporter live on :9200` → rồi `Predicted: ... | Action: WARM_UP`.

> **Vì sao luôn dùng `--fast`:** mode thường cần **60 phút** lịch sử (12 điểm × bins 5 phút) mới chạy → hay báo `Not enough data`. `--fast` chỉ cần **12 phút** (12 điểm × bins 1 phút), lại phản ứng nhanh hơn khi demo.

### Terminal 2 — LOCUST (sinh traffic)
```bash
cd ~/Coding/NT2204.CH201
~/Library/Python/3.9/bin/locust -f locust/locustfile_diurnal.py --headless \
  --host http://localhost:8080 --users 80 --spawn-rate 5 --run-time 15m
```

### Xem Grafana
http://localhost:3000/d/lstm-prediction-demo → **Last 15 minutes** → refresh **5s**.

---

## 3. Kịch bản cold start vs warm (đo độ trễ)

> Số liệu "đắt giá" nhất của đồ án: chênh lệch độ trễ khi container đã **ấm
> (warm)** so với khi phải **khởi tạo lại từ 0 (cold start)**. **ĐO LẠI ngay
> trước khi quay/thuyết trình** — cluster đã dựng lại nhiều lần, số cũ (từng
> ghi 517ms) không còn đáng tin trên cluster hiện tại; luôn lấy số mới.
> Chỉ cần gateway `:8080` reachable — KHÔNG cần scheduler/locust đang chạy.
> Nếu `:8080` chưa mở: `kubectl -n openfaas port-forward svc/gateway 8080:8080 &`.

### Cách đo — dùng đúng retry-loop, KHÔNG dùng 1 curl đơn lẻ
Một `curl` đơn lẻ ngay sau `delete pod` dính **race condition**: nếu rơi đúng
lúc chưa có pod nào (giữa lúc xoá pod cũ và OpenFaaS tạo pod mới), gateway trả
`No endpoints available` trong <50ms — trông như cold start "siêu nhanh" giả
tạo, không đo được gì. Retry-loop đo **tổng thời gian thật** cho tới khi có
response 200, ổn định hơn hẳn.

> **Đọc kết quả:** mọi lệnh in kèm `HTTP %{http_code}` — PHẢI thấy `HTTP 200`
> mới tính đo thành công. Thiếu `%{http_code}` thì một lỗi trả nhanh (~20ms) và
> một request thành công cũng nhanh sẽ in thời gian giống nhau, không phân biệt
> được bằng mắt.

```bash
cd ~/Coding/NT2204.CH201

echo "=== WARM (không cold start) ==="
kubectl -n openfaas-fn scale deploy fn-heavy --replicas=1 && sleep 3
curl -s -o /dev/null -w "Warm: %{time_total}s (HTTP %{http_code})\n" \
  -d '{"size":100}' http://127.0.0.1:8080/function/fn-heavy

echo "=== COLD START (retry-loop, đo tổng thời gian thật) ==="
kubectl -n openfaas-fn scale deploy fn-heavy --replicas=0
kubectl -n openfaas-fn delete pod -l faas_function=fn-heavy --force --grace-period=0 >/dev/null 2>&1
START=$(date +%s.%N); ATTEMPTS=0
until curl -s -o /dev/null -w "%{http_code}" -d '{"size":100}' \
      http://127.0.0.1:8080/function/fn-heavy 2>/dev/null | grep -q "200"; do
  ATTEMPTS=$((ATTEMPTS+1)); sleep 0.05
done
END=$(date +%s.%N)
echo "Cold (tổng thời gian, $ATTEMPTS lần retry): $(echo "$END - $START" | bc)s"

# Dọn về mốc nghỉ sau khi đo
kubectl -n openfaas-fn scale deploy --all --replicas=1
```

### Số tham chiếu (đo 2026-06-29 — PHẢI đo lại trước khi trình bày)
| Trạng thái | Độ trễ | Ghi chú |
|---|---|---|
| **Warm** (container sẵn) | ~7 ms | `scale=1`, gọi ngay |
| **Cold start** (khởi tạo lại) | ~1.85 s | trung bình 2 lần: 1.94s/19 retry, 1.77s/17 retry |

> Muốn nêu thêm "thời gian khởi tạo container thuần" (không tính phần bị từ
> chối): đo một curl đúng lúc pod đang `ContainerCreating` cho ~467ms. Nhưng
> **1.85s phản ánh đúng hơn trải nghiệm người dùng thật** → dùng số này làm số
> liệu chính khi thuyết trình.

---

## 4. Đóng terminal nào để thấy gì

| Muốn xem | Thao tác | Kết quả |
|---|---|---|
| **Scale UP** (khả kiến) | `kubectl -n openfaas-fn scale deploy --all --replicas=1` → GIỮ scheduler chạy | tick sau (~30s) pod 3 → 6; log `WARM_UP` |
| **Steady** | Mở cả 2 terminal | pod tự dao động theo traffic thật (xem "Ngưỡng scale" dưới đây) |
| **Dừng hẳn** | `Ctrl-C` Terminal 2 (locust) trước → rồi `Ctrl-C` Terminal 1 (đợi `Scheduler stopped by user`) | mọi thứ dừng sạch |

> ⚠️ **Đừng `Ctrl-C` Terminal 1 (scheduler)** trừ khi muốn dừng hẳn — giết nó = đóng băng pod ở mức
> hiện tại + Grafana **"failed to fetch"** (`:9200` chết theo).

> 🟢 **CẬP NHẬT 2026-07-25 — replicas GIỜ TỰ GIẢM VỀ 3 khi traffic thấp (đã fix + kiểm chứng live).**
> Bản cũ có 2 bug khiến replicas ghim cứng ở 6 mọi lúc: (1) `predicted` (đơn vị invocation) bị dùng
> THẲNG làm số pod, không quy đổi qua năng lực/pod; (2) cửa sổ đo traffic 5 phút dài hơn cả pha "thấp"
> của chu kỳ diurnal (165s) nên luôn bị pha cao trước đó lẫn vào. Đã sửa: thêm hằng số
> `CAPACITY_PER_POD=5000` (common.py) để quy đổi đúng, và rút cửa sổ đo về **1 phút**
> (`get_current_invocation_rate()`). Kiểm chứng live 2026-07-25 (traffic diurnal thật, ~9-72k
> inv/5min): pod dao động đúng theo tải — đáy chu kỳ về **3** (1/1/1), đỉnh chu kỳ vẫn **6** (không đổi
> so với trước, không thụt lùi), phục hồi 3→6 chỉ mất ~30s (1 tick). Có ghi nhận ~0.01% request lỗi
> đúng lúc pod mới khởi động trong pha scale-UP (cold-start tự nhiên của chính pod mới) — không phải
> lỗi hệ thống, và là bằng chứng thực nghiệm cho giá trị của pre-warming.

### Ngưỡng scale (thực tế, đã kiểm chứng live)
`target_total = clamp(int(predicted/CAPACITY_PER_POD × 1.2), 1, 9)`, chia 60/30/10% + chặn 3/hàm.
Với traffic diurnal thật (~9k-72k inv/5min): đáy chu kỳ (~9-10k) → target≈2 → pod về **3** (1/1/1);
giữa chu kỳ (~30-45k) → target 5-7 → pod 5; đỉnh chu kỳ (~70k+) → target=9 → pod **6** (khớp hành vi
cũ). Giờ có thể trình diễn scaling **động cả 2 chiều** (lên VÀ xuống) trực tiếp trên Grafana chỉ bằng
cách để chu kỳ diurnal tự chạy — không cần thủ thuật reset `--replicas=1` tay như trước nữa.

---

## 5. Refresh data

### Cách A — nhẹ, KHUYÊN DÙNG (không xoá gì, giữ lịch sử LSTM)
Giữ cả 2 terminal chạy. Trên Grafana đổi khung về **Last 5 minutes** → đoạn cũ trôi ra, đường mới sạch. Xong.

### Cách B — wipe SẠCH toàn bộ lịch sử Prometheus (bảng trống hẳn)
Storage Prometheus là `emptyDir` → xoá pod = TSDB rỗng. Scrape config + dashboard KHÔNG mất.
```bash
kubectl -n mon delete pod prometheus-monitoring-kube-prometheus-prometheus-0
kubectl -n mon get pod prometheus-monitoring-kube-prometheus-prometheus-0 -w   # đợi READY 2/2 rồi Ctrl-C
```
> ⚠️ Wipe cũng **xoá lịch sử invocation mà LSTM đọc vào** → sau đó scheduler sẽ `Not enough data`
> vài phút cho tới khi locust bơm lại đủ ~12 phút (nhớ chạy scheduler với `--fast`).
> Chỉ wipe khi thật sự cần bảng trống; muốn "nhìn cho sạch" thì dùng **Cách A**.

### Reset pod về mốc nghỉ (khi đang kẹt ở 6 do lỡ giết scheduler)
```bash
kubectl -n openfaas-fn scale deploy --all --replicas=1     # 3/2/1 → 1/1/1
```

---

## 6. Tắt / mở lại KHÔNG lỗi

- Luôn **`Ctrl-C`**, KHÔNG bấm X. Đóng cửa sổ để lại process mồ côi giữ port `:9200`.
- **Trước mỗi lần mở scheduler**, dọn port 1 nhịp:
  ```bash
  pkill -f scheduler.py 2>/dev/null; sleep 1
  ```
- Kiểm port sạch bất cứ lúc nào:
  ```bash
  lsof -i :9200      # không in gì = sạch, sẵn sàng mở lại
  ```

---

## 7. Xử lý lỗi (đều là lỗi đã gặp thật)

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| `Not enough data, skipping` | Prometheus chưa đủ 60' lịch sử (mode thường cần 12 điểm 5-phút) | Chạy scheduler với **`--fast`**; đảm bảo locust đang bắn (mục 8) |
| `Address already in use` / lỗi port 9200 khi mở lại | scheduler cũ còn sống giữ port | `pkill -f scheduler.py; sleep 1` rồi chạy lại |
| Grafana **"failed to fetch"** — (a) | Đã giết scheduler → `:9200` chết | Bật lại Terminal 1; đừng giết scheduler để giảm tải (tắt locust thay vào đó) |
| Grafana **"failed to fetch"** — (b) | **Grafana pod chết** (`2/3`, RAM 256Mi) — `:9200` vẫn sống nhưng `localhost:3000` không phản hồi | Restart Grafana + import lại → **mục 7b** |
| Pod kẹt ở 6, không tự xuống | scheduler bị giết nên không ai scale | `kubectl -n openfaas-fn scale deploy --all --replicas=1`, hoặc bật lại scheduler + tắt locust |
| Dashboard biến mất | Grafana không bật persistence, pod restart là mất | Import lại (mục 1.4) |

### 7b. Grafana "failed to fetch" — phân biệt 2 nguyên nhân
Chẩn đoán nhanh (chạy cả 3):
```bash
curl -s localhost:9200/metrics | grep lstm_predicted                 # TRỐNG = scheduler/exporter chết (a)
curl -s -o /dev/null -w "%{http_code}\n" localhost:3000/api/health    # !=200 = Grafana pod chết (b)
kubectl -n mon get pods -l app.kubernetes.io/name=grafana             # thấy 2/3 = container chính hỏng
```
- **(a) Scheduler chết** → bật lại Terminal 1 (mục 2).
- **(b) Grafana pod chết** (RAM 256Mi hay chết ngầm) → restart + import lại:
```bash
kubectl -n mon rollout restart deploy monitoring-grafana
kubectl -n mon rollout status deploy monitoring-grafana --timeout=120s
until [ "$(curl -s -o /dev/null -w %{http_code} localhost:3000/api/health)" = "200" ]; do sleep 3; done
cd ~/Coding/NT2204.CH201 && ./venv/bin/python3 - <<'PY'
import json, requests
d = json.load(open('infra/grafana-dashboard-prediction.json'))
d.pop('__inputs', None); d.pop('__requires', None)
d = json.loads(json.dumps(d).replace('${DS_PROMETHEUS}', 'prometheus')); d['id'] = None
print(requests.post('http://localhost:3000/api/dashboards/db',
    json={'dashboard': d, 'overwrite': True}, auth=('admin','admin')).status_code)
PY
```
- **Phòng tái diễn** (tăng RAM Grafana lên 512Mi): sửa `infra/prometheus-values.yaml`
  (`grafana.resources.limits.memory: 512Mi`) rồi
  `helm upgrade monitoring prometheus-community/kube-prometheus-stack -n mon -f infra/prometheus-values.yaml`
  (upgrade sẽ restart Grafana → import lại dashboard sau đó).

---

## 8. Kiểm tra nhanh (health check)

```bash
kubectl -n openfaas-fn get deploy                       # replicas hiện tại (3/2/1 = tải cao)
curl -s localhost:9200/metrics | grep lstm_predicted    # exporter sống?
lsof -i :9200                                            # port sạch?

# traffic có đang bắn + đủ lịch sử cho --fast chưa:
cd ~/Coding/NT2204.CH201 && ./venv/bin/python3 - <<'PY'
import requests, time
p="http://localhost:9090"; now=time.time()
def qr(expr,span,step):
    r=requests.get(f"{p}/api/v1/query_range",params={"query":expr,"start":now-span,"end":now,"step":step},timeout=10)
    res=r.json()["data"]["result"]; return len(res[0]["values"]) if res else 0
cur=requests.get(f"{p}/api/v1/query",params={"query":"sum(rate(gateway_function_invocation_total[1m]))"},timeout=10).json()["data"]["result"]
print("traffic 1m rate:", cur[0]["value"][1] if cur else "0 (locust chưa bắn)")
print("điểm 1-min trong 12':", qr("sum(rate(gateway_function_invocation_total[1m]))*60",720,"60s"), "/12  (--fast cần >=12)")
PY
```

---

## 9. Tham chiếu nhanh

| Mục | Giá trị |
|---|---|
| Thư mục gốc | `~/Coding/NT2204.CH201` |
| Gateway | http://localhost:8080 |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 (admin/admin) |
| Dashboard | http://localhost:3000/d/lstm-prediction-demo |
| Namespaces | `openfaas`, `openfaas-fn`, `mon` |
| Helm releases | `monitoring` (ns `mon`), `openfaas` (ns `openfaas`) |
| Prometheus pod | `prometheus-monitoring-kube-prometheus-prometheus-0` (ns `mon`) |
| Grafana pod | `monitoring-grafana-*` (ns `mon`), 3 container → khoẻ là `3/3` |
| Hàm | `fn-light` / `fn-medium` / `fn-heavy` (ns `openfaas-fn`); phân bố 60/30/10% |
| Logic scale | `target_total = clamp(int(pred/CAPACITY_PER_POD×1.2), 1, 9)`, `CAPACITY_PER_POD=5000`; mỗi hàm = `clamp(int(target×ratio), 1, 3)`. Traffic thấp (~9-10k inv/5min) → pod **3**; traffic đỉnh (~70k+) → pod **6** (khớp hành vi cũ). Cửa sổ đo traffic: **1 phút** (trước là 5 phút) |
| Exporter | `:9200` (chạy TRONG scheduler → chết theo scheduler) |
| locust | `~/Library/Python/3.9/bin/locust` (system tool, KHÔNG ở venv) |
