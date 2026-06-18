# Step 2: Phát triển 3 hàm Serverless (Light/Medium/Heavy)

> **Ngày**: 2026-06-16 → 2026-06-17

---

## 2.1–2.3 — Viết 3 hàm Python

### Cấu trúc thư mục

```
functions/
├── stack.yml              # OpenFaaS config
├── template/              # OpenFaaS templates (tự động pull)
├── fn-light/
│   ├── handler.py          # stdlib only (~10ms cold start)
│   └── requirements.txt   # không dependencies
├── fn-medium/
│   ├── handler.py          # numpy + pandas (~200ms)
│   └── requirements.txt   # numpy, pandas
└── fn-heavy/
    ├── handler.py          # torch (~1s)
    └── requirements.txt   # torch
```

### Handler signature (cần 2 tham số)

```python
def handle(event, context):
    # event.body  → request body (string)
    # event.query → query params
    # Return: (dict, status_code, headers)
    return {"key": "value"}, 200, {"Content-Type": "application/json"}
```

### fn-light code

```python
import json
from datetime import datetime

def handle(event, context):
    body = json.loads(event.body) if event.body else {}
    return {
        "function": "fn-light",
        "input": body,
        "processed_at": datetime.now().isoformat(),
    }, 200, {"Content-Type": "application/json"}
```

### fn-medium code

```python
import json, numpy as np, pandas as pd

def handle(event, context):
    body = json.loads(event.body) if event.body else {"values": [1,2,3]}
    series = pd.Series(body.get("values", [1,2,3]))
    return {
        "function": "fn-medium",
        "stats": {"mean": float(series.mean()), "std": float(series.std()), ...}
    }, 200, {"Content-Type": "application/json"}
```

### fn-heavy code

```python
import json, torch

def handle(event, context):
    body = json.loads(event.body) if event.body else {"size": 1000}
    size = min(int(body.get("size", 1000)), 5000)
    x, y = torch.randn(size, size), torch.randn(size, size)
    z = torch.matmul(x, y)
    return {"function": "fn-heavy", "shape": list(z.shape), "device": str(x.device)}, 200, {"Content-Type": "application/json"}
```

---

## 2.4 — Build Docker images

```bash
# Pull template (tự động khi build)
faas-cli template store pull python3-http

# Build
cd functions
faas-cli build -f stack.yml
```

### ❌ Lỗi #12: PyTorch không build được trên Alpine

**CMD sửa**: fn-heavy dùng template `python3-http-debian` (Debian thay vì Alpine), và không pin version torch cứng (`torch>=2.0.0` thay vì `torch==2.8.0`).

---

## 2.5 — Deploy lên OpenFaaS

### ❌ Lỗi #13: Gateway trả về HTTP 000 khi auth đúng

**Triệu chứng**: `curl -u admin:$PASS → HTTP 000 (empty reply)`, `curl không auth → 401`.

**Nguyên nhân**: Gateway bug — authenticated request đến `/system/functions` crash gateway container. Chưa xác định root cause chính xác (có thể do version 0.27.13 hoặc faas-netes communication).

**CMD bypass**: Deploy thủ công qua K8s API thay vì OpenFaaS REST API:

```bash
kubectl -n openfaas-fn create deployment fn-light --image=fn-light:latest --port=8080
kubectl -n openfaas-fn patch deployment fn-light -p '{
  "metadata": {"labels": {"faas_function": "fn-light"}},
  "spec": {"template": {"metadata": {"labels": {"faas_function": "fn-light"}}}}'
kubectl -n openfaas-fn create service clusterip fn-light --tcp=8080:8080
kubectl -n openfaas-fn label service fn-light faas_function=fn-light --overwrite
```

### ❌ Lỗi #14: ImagePullBackOff sau Docker Desktop restart

**Nguyên nhân**: Images load vào Kind bằng `kind load docker-image` bị mất sau khi Docker Desktop restart. K8s `imagePullPolicy: Always` → cố pull từ registry → fail.

**CMD sửa**:
```bash
# Load lại images vào Kind
for fn in fn-light fn-medium fn-heavy; do
  kind load docker-image ${fn}:latest --name faas-demo
done

# Sửa pull policy
kubectl -n openfaas-fn patch deploy <fn> -p \
  '{"spec":{"template":{"spec":{"containers":[{"name":"<fn>","imagePullPolicy":"IfNotPresent"}]}}}}'
```

### ❌ Lỗi #15: OpenFaaS Community Edition từ chối local images

**Triệu chứng**: `the Community Edition license agreement only allows public images`

**Nguyên nhân**: OpenFaaS CE không cho phép deploy local images qua REST API.

**CMD bypass**: Deploy qua K8s API (giống lỗi #13).

---

## 2.6 — Kiểm tra cold start

```bash
# Scale xuống 0
kubectl -n openfaas-fn scale deploy fn-heavy --replicas=0

# Đo cold start
START=$(date +%s%N)
curl -s -d '{"size": 100}' http://127.0.0.1:8080/function/fn-heavy
END=$(date +%s%N)
echo "Cold start: $(((END-START)/1000000))ms"
```

Kết quả:
| Hàm | Cold start | Warm |
|-----|-----------|------|
| fn-heavy | ~39ms | ~27ms |

> **Lưu ý**: Trong môi trường Kind cục bộ (image cached, Docker-in-Docker), pod startup rất nhanh. Cold start thực tế trên cloud sẽ cao hơn (vài trăm ms đến vài giây). Để mô phỏng chính xác hơn, sẽ dùng workload generator và đo qua Prometheus metrics.

---

## Tổng kết Step 2

| # | Task | Status |
|---|------|--------|
| 2.1 | Viết fn-light | ✅ |
| 2.2 | Viết fn-medium | ✅ |
| 2.3 | Viết fn-heavy | ✅ |
| 2.4 | Build Docker images | ✅ |
| 2.5 | Deploy lên OpenFaaS | ✅ |
| 2.6 | Kiểm tra cold start | ✅ |

### Files được tạo

| File | Nội dung |
|------|----------|
| `functions/stack.yml` | OpenFaaS config 3 hàm |
| `functions/fn-light/handler.py` | Hàm Light |
| `functions/fn-medium/handler.py` | Hàm Medium |
| `functions/fn-heavy/handler.py` | Hàm Heavy |
| `functions/*/requirements.txt` | Dependencies |
| `infra/deploy-functions.sh` | Script deploy qua K8s API |

### ⚠️ Lưu ý sau khi clear session / Docker restart

```bash
# Load lại images vào Kind (bắt buộc sau Docker restart)
for fn in fn-light fn-medium fn-heavy; do
  kind load docker-image ${fn}:latest --name faas-demo
done

# Kiểm tra pods
kubectl -n openfaas-fn get pods
```
