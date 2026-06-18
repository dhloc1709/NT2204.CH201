# Step 3: Workload Generator (Locust)

> **Ngày**: 2026-06-17

---

## Cấu trúc

```
locust/
├── locustfile_bursty.py    # Bursty: idle 10p → burst 2p (100 users)
├── locustfile_periodic.py  # Periodic: mỗi 15p có 5p batch (50 users)
├── locustfile_diurnal.py   # Diurnal: theo giờ (80/30/10 users)
└── locustfile_sparse.py    # Sparse: ~5 req/min (3-5 users)
```

## Thiết kế chung

Mỗi locustfile có:
- `ServerlessUser(HttpUser)`: chạy 3 task (fn-light 60%, fn-medium 30%, fn-heavy 10%)
- `LoadTestShape` (trừ sparse): điều khiển số lượng user theo thời gian

### Task distribution
```python
@task(6)  def call_light(self): ...   # 60%
@task(3)  def call_medium(self): ...  # 30%
@task(1)  def call_heavy(self): ...   # 10%
```

## Cách chạy

```bash
# Sparse (đơn giản nhất, không cần shape)
locust -f locustfile_sparse.py --headless \
  --host http://127.0.0.1:8080 --users 5 --spawn-rate 1

# Bursty (tự động cycle 12 phút)
locust -f locustfile_bursty.py --headless \
  --host http://127.0.0.1:8080

# Periodic (tự động cycle 15 phút)
locust -f locustfile_periodic.py --headless \
  --host http://127.0.0.1:8080

# Diurnal (theo giờ thực tế)
locust -f locustfile_diurnal.py --headless \
  --host http://127.0.0.1:8080
```

## Kết quả test nhanh

```
Sparse (5s, 3 users):
  POST /function/fn-light: 3 req, avg 17ms, min 11ms, max 28ms ✅

Bursty (8s, burst pattern):
  POST /function/fn-light: phản hồi 200 OK
  POST /function/fn-medium: phản hồi 200 OK
```

---

## Tổng kết Step 3

| # | Task | Status |
|---|------|--------|
| 3.1 | Bursty | ✅ |
| 3.2 | Periodic | ✅ |
| 3.3 | Diurnal | ✅ |
| 3.4 | Sparse | ✅ |
| 3.5 | Verify | ✅ |
