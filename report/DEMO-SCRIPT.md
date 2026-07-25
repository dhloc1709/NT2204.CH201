# DEMO SCRIPT — file DUY NHẤT để quay (3 phần)

> Quay theo file này từ trên xuống. Cần chi tiết setup/lỗi → tra `DEMO-RUNBOOK.md`.
> Hạ tầng phải đang chạy (cluster Kind + Grafana + Prometheus). Kiểm tra nhanh:
> ```bash
> docker ps --filter name=faas-demo --format '{{.Names}}: {{.Status}}'
> curl -s -o /dev/null -w "gateway %{http_code}\n"    http://127.0.0.1:8080/
> curl -s -o /dev/null -w "prometheus %{http_code}\n" http://localhost:9090/-/ready
> curl -s -o /dev/null -w "grafana %{http_code}\n"    http://localhost:3000/api/health
> ```

---

## PHẦN A — So sánh thời gian: Warm vs Cold (2 kịch bản)

> ĐO LẠI ngay trước khi quay để lấy số mới; đọc con số vừa đo (KHÔNG đọc số cũ).
> Chỉ cần gateway :8080 — KHÔNG cần scheduler/locust chạy.
> PHẢI thấy `HTTP 200` mới tính là đo thành công.

```bash
cd ~/Coding/NT2204.CH201

echo "=== KỊCH BẢN 1 — WARM (container đã sẵn) ==="
kubectl -n openfaas-fn scale deploy fn-heavy --replicas=1 && sleep 3
curl -s -o /dev/null -w "Warm: %{time_total}s (HTTP %{http_code})\n" \
  -d '{"size":100}' http://127.0.0.1:8080/function/fn-heavy

echo "=== KỊCH BẢN 2 — COLD START (retry-loop, đo tổng thời gian thật) ==="
kubectl -n openfaas-fn scale deploy fn-heavy --replicas=0
kubectl -n openfaas-fn delete pod -l faas_function=fn-heavy --force --grace-period=0 >/dev/null 2>&1
START=$(date +%s.%N); ATTEMPTS=0
until curl -s -o /dev/null -w "%{http_code}" -d '{"size":100}' \
      http://127.0.0.1:8080/function/fn-heavy 2>/dev/null | grep -q "200"; do
  ATTEMPTS=$((ATTEMPTS+1)); sleep 0.05
done
END=$(date +%s.%N)
echo "Cold (tổng thời gian, $ATTEMPTS lần retry): $(echo "$END - $START" | bc)s"

# dọn về mốc nghỉ
kubectl -n openfaas-fn scale deploy --all --replicas=1
```

**Số tham chiếu (đo lại 2026-07-15, N=10 — phải khớp slide):**
| Trạng thái | Độ trễ |
|---|---|
| Warm (container sẵn) | ~**5.5 ms** |
| Cold start (tổng trễ client) | ~**1.55 s** (trung vị 1.32s; chênh ~280×) |

> Vì sao dùng retry-loop chứ không 1 curl đơn lẻ: 1 curl ngay sau khi xoá pod dễ
> dính "No endpoints available" trả <50ms → cold start "giả nhanh". Retry-loop đo
> đúng tổng thời gian tới khi có HTTP 200.

---

## PHẦN B — Demo dự đoán LSTM (Grafana, 3 panel)

**Terminal 1 — SCHEDULER** (dự đoán + scale + cấp data cổng :9200):
```bash
cd ~/Coding/NT2204.CH201/scripts
pkill -f scheduler.py 2>/dev/null; sleep 1
../venv/bin/python3 scheduler.py --mode lstm --interval 30 --scale-factor 0.0001 --fast --export-metrics
```
Chờ log `Prometheus exporter live on :9200` rồi `Predicted: ... | Action: ...`.

**Terminal 2 — LOCUST** (sinh traffic):
```bash
cd ~/Coding/NT2204.CH201
~/Library/Python/3.9/bin/locust -f locust/locustfile_diurnal.py --headless \
  --host http://localhost:8080 --users 80 --spawn-rate 5 --run-time 15m
```

**Xem:** http://localhost:3000/d/lstm-prediction-demo → góc phải chọn **Last 15 minutes**, refresh **5s**. Ba panel:
1. **Predicted vs Actual** — hai đường bám cùng nhịp lên/xuống. Chủ động chỉ khoảng LỆCH BIÊN ĐỘ = domain-shift Azure→local (calibration), KHÔNG phải sai dự đoán.
2. **Target vs Current replicas** — thấy pod scale-UP.
3. **CLS online**.

**Muốn quay cảnh scale-UP 3→6** (vì bình thường pod ghim ở 6): giữ scheduler chạy, mở terminal khác gõ:
```bash
kubectl -n openfaas-fn scale deploy --all --replicas=1
```
→ tick sau (~30s) pod 3 → 6, log `WARM_UP`.

> ⚠️ KHÔNG diễn scale-DOWN live: mode lstm khi tải≈0 vẫn predicted ở sàn Azure →
> target cao → pod GIỮ ở 6, không tự tụt. Chuyện tiết kiệm chi phí kể qua BẢNG
> so sánh (slide 16), không diễn bằng replicas động.

---

## Dọn dẹp (đúng thứ tự)
- **Nguyên tắc vàng:** scheduler mở TRƯỚC / đóng SAU; locust mở SAU / đóng TRƯỚC.
- Tắt bằng **Ctrl-C** (KHÔNG bấm nút X — để lại process mồ côi giữ port).
- Thứ tự: Ctrl-C Terminal 2 (locust) trước → rồi Ctrl-C Terminal 1 (đợi `Scheduler stopped by user`).
