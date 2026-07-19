# DEMO GRAFANA — Cách A: Output dự đoán (Predicted vs Actual)

> ✅ **ĐÃ TEST END-TO-END THÀNH CÔNG (2026-07-13)**. Chuỗi predicted→exporter→Prometheus→Grafana
> chạy thật với scheduler LSTM + locust diurnal. Bằng chứng: `models/grafana_demo_proof.png`.
> Config thật đã kiểm chứng (khác vài chỗ so với dự đoán ban đầu bên dưới):
> - Prometheus release = **`monitoring`** ở namespace **`mon`** (không phải `kube-prom`/`monitoring`).
> - Kind KHÔNG có `host.docker.internal`; IP cluster→host thật là **`192.168.65.254`** (Docker Desktop host-gateway). Đã đặt trong `infra/prometheus-values.yaml`.
> - Đã thêm Prometheus **NodePort 32090** (→ host `localhost:9090`) để scheduler query được.
> - Grafana ở **`localhost:3000`** (admin/admin). Import dashboard bằng API (xem cuối file).

Mục tiêu: trên Grafana hiện **1 đường predicted (ŷ)** và **1 đường actual** chạy real-time,
bám cùng nhịp lên/xuống; chủ động chỉ ra khoảng lệch biên độ và giải thích đó là
domain-shift Azure→local (calibration). Đây là điểm biến hạn chế thành hiểu sâu.

## Thành phần đã dựng
| File | Vai trò |
|---|---|
| `scripts/prediction_exporter.py` | Exporter Prometheus (5 gauge) chạy trên host, cổng `:9200/metrics` |
| `scripts/scheduler.py` | Đã hook: cờ `--export-metrics` đẩy predicted/actual/target/current/cls mỗi tick |
| `infra/prometheus-values.yaml` | Thêm `additionalScrapeConfigs` job `lstm-scheduler` → `host.docker.internal:9200` |
| `infra/grafana-dashboard-prediction.json` | Dashboard 3 panel (import thẳng vào Grafana) |

> Lưu ý: **actual đã sẵn trong Prometheus** (metric gateway), nhưng ở đây ta export
> `lstm_actual_invocations` = invocation-rate scheduler quan sát ngay tại thời điểm dự
> đoán, để predicted & actual **cùng thang, cùng nguồn** → so sánh trung thực.

## Các bước chạy (khi cluster đã bật)

**0. Bật hạ tầng** (cluster hiện đang tắt — xem Phụ lục report / `setup/step1-infra.md`):
```bash
kind create cluster --config infra/kind-config.yaml
bash infra/deploy-functions.sh
```

**1. Cài dependency** (đã cài sẵn trong venv):
```bash
venv/bin/pip install prometheus_client
```

**2. Áp scrape config + Prometheus NodePort** (helm upgrade — release `monitoring`, ns `mon`):
```bash
helm upgrade monitoring prometheus-community/kube-prometheus-stack \
  -n mon -f infra/prometheus-values.yaml
# đợi ~60-70s để operator reload; kiểm tra target UP:
curl -s "http://localhost:9090/api/v1/targets?state=active" | \
  python3 -c "import sys,json;print([t['health'] for t in json.load(sys.stdin)['data']['activeTargets'] if 'lstm' in t['labels'].get('job','')])"
```

**3. Khởi động scheduler kèm exporter:**
```bash
cd scripts && ../venv/bin/python3 scheduler.py --mode lstm --interval 30 \
  --scale-factor 0.0001 --export-metrics
# kiểm tra exporter sống: curl -s localhost:9200/metrics | grep lstm_
```

**4. Sinh tải để có traffic thật** (chọn 1 workload, ví dụ diurnal có lên/xuống rõ):
```bash
locust -f locust/locustfile_diurnal.py --headless \
  --host http://localhost:8080 --users 80 --spawn-rate 5 --run-time 15m
```

**5. Import dashboard vào Grafana** (`localhost:3000`, admin/admin) — bằng UI hoặc API.

UI: Dashboards → New → Import → Upload `infra/grafana-dashboard-prediction.json` → chọn datasource Prometheus.

API (đã dùng, khỏi cần login UI để import):
```bash
python3 - <<'PY'
import json, requests
d = json.load(open('infra/grafana-dashboard-prediction.json'))
d.pop('__inputs', None); d.pop('__requires', None)
d = json.loads(json.dumps(d).replace('${DS_PROMETHEUS}', 'prometheus')); d['id'] = None
r = requests.post('http://localhost:3000/api/dashboards/db',
    json={'dashboard': d, 'overwrite': True}, auth=('admin','admin'))
print(r.status_code, r.json().get('url'))
PY
```
Sau đó mở `http://localhost:3000/d/lstm-prediction-demo` (đăng nhập admin/admin).

## Kịch bản nói khi demo (Cách A)
1. Chỉ **panel 1**: "Đường xanh là dự đoán ŷ của LSTM cho 5 phút tới, đường cam là traffic thật."
2. Khi traffic tăng: "Đường xanh nhấc lên **trước** đường cam — model đoán trước được xu hướng."
3. Về khoảng lệch biên độ: "Hai đường **cùng nhịp** nhưng lệch độ lớn. Vì LSTM huấn luyện trên
   thang Azure (hàng triệu invocation), traffic local nhỏ hơn nhiều bậc — đây là **domain-shift**,
   đúng hạn chế calibration nhóm đã ghi rõ trong report (Mục Hạn chế). R² offline vẫn cao nhất (0.760)."
4. **Panel 2**: "Target replica (bậc thang) bám theo dự đoán; giới hạn ở Wmax=3/hàm nên bão hòa ở 6."
5. **Panel 3**: "CLS online — cân bằng latency/chi phí mỗi tick."

## Xử lý sự cố
- **Panel trống / no data**: kiểm tra Prometheus có scrape được exporter không — vào
  `localhost:9090` (hoặc port-forward Prometheus) → Status → Targets → tìm job `lstm-scheduler`.
- **Target DOWN (host.docker.internal không resolve)**: trên một số setup Kind, pod không
  resolve được `host.docker.internal`. Thay bằng **IP LAN của máy host** trong
  `infra/prometheus-values.yaml` (job `lstm-scheduler` → targets), rồi `helm upgrade` lại.
  Lấy IP: `ipconfig getifaddr en0`.
- **Không muốn đụng Prometheus**: có thể chạy `scheduler.py --export-metrics` rồi thêm một
  Prometheus datasource phụ trong Grafana trỏ thẳng tới một Prometheus standalone scrape
  `localhost:9200` — nhưng cách helm-upgrade ở trên là gọn nhất.

## Trạng thái hiện tại
- Exporter + scheduler hook + dashboard JSON: **đã test standalone OK** (exporter serve đúng 5 metric).
- Chưa test end-to-end với cluster vì **cluster đang tắt**. Khi bật lại cluster, chạy theo bước 0–5.
