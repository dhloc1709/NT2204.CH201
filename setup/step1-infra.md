# Step 1: Triển khai hạ tầng Serverless

> **Ngày**: 2026-06-15
> **Thành phần**: Kind cluster → OpenFaaS → Function test

---

## 1.1 — Tạo Kind cluster `faas-demo`

### File config Kind

Tạo file `infra/kind-config.yaml`:

```bash
mkdir -p infra
```

```yaml
# infra/kind-config.yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
name: faas-demo
nodes:
  - role: control-plane
    extraPortMappings:
      - containerPort: 32080
        hostPort: 8080
        protocol: TCP
      - containerPort: 32090
        hostPort: 9090
        protocol: TCP
      - containerPort: 32091
        hostPort: 3000
        protocol: TCP
  - role: worker
  - role: worker
```

### Lệnh đã chạy

```bash
kind create cluster --config infra/kind-config.yaml
```

### Verify

```bash
kubectl cluster-info --context kind-faas-demo
kubectl get nodes -o wide
```

### Kết quả

```
NAME                      STATUS   ROLES           AGE   VERSION
faas-demo-control-plane   Ready    control-plane   12m   v1.36.1
faas-demo-worker          Ready    <none>          12m   v1.36.1
faas-demo-worker2         Ready    <none>          12m   v1.36.1
```

Không có lỗi.

✅ **Done** — 3 node Ready (1 control-plane + 2 worker), K8s v1.36.1

---

## 1.2 — Cài OpenFaaS

### Lệnh đã chạy

```bash
# Thêm Helm repo
helm repo add openfaas https://openfaas.github.io/faas-netes/
helm repo update

# Tạo namespaces
kubectl create namespace openfaas
kubectl create namespace openfaas-fn

# Sinh password (LƯU Ý: password này sau đó bị Helm ghi đè, xem lỗi #3 bên dưới)
head -c 12 /dev/urandom | base64 | tr -dc 'a-zA-Z0-9' | head -c 16 > infra/openfaas-password.txt

# Cài OpenFaaS
helm upgrade openfaas --install openfaas/openfaas \
  --namespace openfaas \
  --set functionNamespace=openfaas-fn \
  --set basic_auth=true \
  --set serviceType=NodePort \
  --set gateway.directFunctions=false \
  --set gateway.nodePort=32080 \
  --set basicAuthPlugin.replicas=1 \
  --set queueWorker.replicas=1 \
  --set faasIdler.dryRun=false \
  --set ingressOperator.create=false \
  --set nats.streaming.replicas=1 \
  --set alertmanager.create=false \
  --set prometheus.create=false \
  --set openfaasPro=false \
  --set clusterRole=false
```

### Verify pods

```bash
kubectl -n openfaas get pods -o wide
kubectl -n openfaas get deployments -l "release=openfaas, app=openfaas"
```

### Kết quả

```
NAME                            READY   STATUS    AGE
gateway-6d5c657d6c-txq2x        2/2     Running   5m48s
nats-55fc48f684-clv5c           1/1     Running   5m48s
queue-worker-589b4494bf-mclwk   1/1     Running   5m48s
```

### ❌ Lỗi & cách sửa

#### Lỗi #1: Gateway service vẫn là ClusterIP (NodePort bị ignore)

**Triệu chứng**:

```bash
$ kubectl -n openfaas get svc gateway
NAME      TYPE        CLUSTER-IP     PORT(S)    AGE
gateway   ClusterIP   10.96.55.200   8080/TCP   14m
```

**Nguyên nhân**: Phiên bản Helm chart OpenFaaS hiện tại không dùng key `serviceType` và `gateway.nodePort` như tài liệu cũ nữa. Chart đã thay đổi cấu trúc values, các `--set` này bị bỏ qua, service mặc định là ClusterIP.

**CMD sửa**:

```bash
# Patch trực tiếp service sang NodePort
kubectl -n openfaas patch svc gateway \
  -p '{"spec": {"type": "NodePort", "ports": [{"port": 8080, "targetPort": 8080, "nodePort": 31112}]}}'
```

Kết quả sau patch:
```
NAME      TYPE       CLUSTER-IP     PORT(S)          AGE
gateway   NodePort   10.96.55.200   8080:31112/TCP   15m
```

#### Lỗi #2: NodePort 32080 bị chiếm

**Triệu chứng**:

```bash
$ kubectl -n openfaas patch svc gateway -p '{"spec": ..., "nodePort": 32080}'
The Service "gateway" is invalid: spec.ports[0].nodePort: Invalid value: 32080: provided port is already allocated
```

**Nguyên nhân**: Port 32080 đã được Kind cluster allocate cho mục đích khác (có thể cho control-plane health check).

**CMD sửa**: Dùng NodePort khác (31112) như trong lỗi #1.

#### Lỗi #3: Password tự sinh không khớp

**Triệu chứng**:

```bash
$ PASSWORD=$(cat infra/openfaas-password.txt)   # password mình tự gen
$ echo -n $PASSWORD | faas-cli login --password-stdin
Unable to login, either username or password is incorrect
```

**Nguyên nhân**: Helm chart OpenFaaS **tự động sinh** password và lưu vào Kubernetes secret `basic-auth`. Password mình tự sinh bằng `base64 | tr` bị Helm chart ghi đè.

**CMD sửa**:

```bash
# Lấy password THỰC từ K8s secret
kubectl -n openfaas get secret basic-auth \
  -o jsonpath="{.data.basic-auth-password}" | base64 --decode > infra/openfaas-password.txt

# Verify password
cat infra/openfaas-password.txt
# Output: of0X0VqtzalC0dWCWXNhCYV5g1dVegOh
```

#### Lỗi #4: Không truy cập được gateway từ host (dù đã NodePort)

**Triệu chứng**:

```bash
$ export OPENFAAS_URL=http://127.0.0.1:8080
$ echo -n $PASSWORD | faas-cli login --password-stdin
# ... timeout hoặc connection refused
```

**Nguyên nhân**: Kind chạy K8s node trong **Docker container**, không phải process trực tiếp trên host. NodePort chỉ expose port **bên trong Docker network** (172.18.0.x), không tự động map ra `localhost` của macOS. File `kind-config.yaml` chỉ map `hostPort:8080 → containerPort:32080`, nhưng NodePort thực tế là 31112 → không khớp.

**CMD sửa**:

```bash
# Dùng kubectl port-forward (cách đơn giản, đáng tin cậy nhất cho dev)
kubectl -n openfaas port-forward svc/gateway 8080:8080 &
```

**Lưu ý**: `port-forward` chạy foreground → dùng `&` để đưa xuống background. Khi tắt terminal hoặc clear session, cần chạy lại lệnh này. **Cách này là tạm thời cho dev**, production cần Ingress hoặc LoadBalancer.

✅ **Done** — OpenFaaS 3 components chạy, API gateway accessible qua port-forward

---

## 1.3 & 1.4 — Deploy và gọi function test

### Login vào gateway

```bash
export OPENFAAS_URL=http://127.0.0.1:8080
PASSWORD=$(cat infra/openfaas-password.txt)
echo -n $PASSWORD | faas-cli login --password-stdin
```

Kết quả:
```
credentials saved for admin http://127.0.0.1:8080
```

### Deploy function test (figlet từ OpenFaaS store)

```bash
export OPENFAAS_URL=http://127.0.0.1:8080
faas-cli store deploy figlet
```

Kết quả:
```
Deployed. 202 Accepted.
URL: http://127.0.0.1:8080/function/figlet
```

### Gọi function test

```bash
echo "Hello FaaS" | faas-cli invoke figlet
```

Kết quả:
```
 _   _      _ _         _____           ____
| | | | ___| | | ___   |  ___|_ _  __ _/ ___|
| |_| |/ _ \ | |/ _ \  | |_ / _` |/ _` \___ \
|  _  |  __/ | | (_) | |  _| (_| | (_| |___) |
|_| |_|\___|_|_|\___/  |_|  \__,_|\__,_|____/
```

✅ **Done** — Function hoạt động, API gateway trả về kết quả đúng.

Không có lỗi ở bước này.

---

## Tổng kết Step 1

| # | Task | Status | Ghi chú |
|---|------|--------|---------|
| 1.1 | Kind cluster `faas-demo` | ✅ Done | 3 node, K8s v1.36.1 |
| 1.2 | Cài OpenFaaS | ✅ Done | Helm chart, 4 lỗi đã fix |
| 1.3 | Deploy function test | ✅ Done | `figlet` từ store |
| 1.4 | Gọi function test | ✅ Done | ASCII art output đúng |

### Files được tạo trong Step 1

| File | Nội dung |
|------|----------|
| `infra/kind-config.yaml` | Config Kind cluster (3 node, port mappings) |
| `infra/openfaas-password.txt` | Password admin OpenFaaS (lấy từ K8s secret) |

### ⚠️ Lưu ý sau khi clear session

Mỗi lần mở session mới, cần chạy lại:

```bash
# Reconnect vào Kind cluster
export KUBECONFIG=~/.kube/config
kubectl config use-context kind-faas-demo

# Port-forward OpenFaaS gateway (bắt buộc)
kubectl -n openfaas port-forward svc/gateway 8080:8080 &

# Set env
export OPENFAAS_URL=http://127.0.0.1:8080
```

Và đảm bảo Docker Desktop đang chạy.

---

## 1.5 — Cài Prometheus + Grafana

### Thêm Helm repo

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update prometheus-community
```

### File cấu hình `infra/prometheus-values.yaml`

```yaml
# Minimal config cho Kind (local dev)
defaultRules:
  create: false

prometheusOperator:
  admissionWebhooks:
    enabled: false
    patch:
      enabled: false

kubeStateMetrics:
  enabled: false

nodeExporter:
  enabled: false

alertmanager:
  enabled: false

prometheus:
  prometheusSpec:
    retention: 2h
    storageSpec: {}
    resources:
      requests: { cpu: 200m, memory: 512Mi }
      limits: { cpu: 500m, memory: 1Gi }

grafana:
  enabled: true
  adminPassword: admin
  persistence:
    enabled: false
  resources:
    requests: { cpu: 100m, memory: 128Mi }
    limits: { cpu: 200m, memory: 256Mi }
  service:
    type: NodePort
    nodePort: 32091
```

### CMD cài đặt

```bash
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitor \
  --create-namespace \
  --values infra/prometheus-values.yaml \
  --timeout 5m
```

> **Lưu ý**: Namespace thực tế dùng là `mon` (lần đầu dùng `monitor` bị failed và namespace kẹt terminating).

### ❌ Lỗi & cách sửa

#### Lỗi #5: Admission webhook job timeout

**Triệu chứng**:
```
Error: failed post-install: resource Job/monitoring/monitoring-kube-prometheus-admission-patch not ready.
status: InProgress, message: Job in progress
context deadline exceeded
```

**Nguyên nhân**: Job `admission-patch` chạy sau khi Helm install bị timeout do resource không đủ hoặc network issue trong Kind.

**CMD sửa**: Disable admission webhooks trong values.yaml:
```yaml
prometheusOperator:
  admissionWebhooks:
    enabled: false
    patch:
      enabled: false
```

#### Lỗi #6: Namespace kẹt ở Terminating

**Triệu chứng**:
```
$ kubectl get namespace monitoring
NAME         STATUS        AGE
monitoring   Terminating   8m44s
```

**Nguyên nhân**: Helm uninstall không clean up hết finalizers, namespace bị kẹt.

**CMD sửa**: Dùng namespace khác (`mon` thay vì `monitor`):
```bash
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --namespace mon --create-namespace ...
```

#### Lỗi #7: Operator crash — TLS secret missing

**Triệu chứng**:
```
level=error msg="failed to create web server" err="failed to load serving certificate and key: open /cert/cert: no such file or directory"
```

**Nguyên nhân**: Dù đã disable admission webhooks (`enabled: false`), operator deployment vẫn mount volume `tls-secret` từ secret `monitoring-kube-prometheus-admission`. Secret không có file `cert` và `key` → crash.

**CMD sửa**:
```bash
# Tạo self-signed TLS cert
openssl req -x509 -newkey rsa:2048 -keyout /tmp/tls.key -out /tmp/tls.crt \
  -days 365 -nodes -subj "/CN=prometheus-operator"

# Tạo generic secret với đúng key name (cert + key, không phải tls.crt + tls.key)
kubectl --namespace mon create secret generic monitoring-kube-prometheus-admission \
  --from-file=cert=/tmp/tls.crt \
  --from-file=key=/tmp/tls.key

# Xóa pod cũ để restart
kubectl --namespace mon delete pod monitoring-kube-prometheus-operator-xxx
```

#### Lỗi #8: Grafana pod stuck ở ContainerCreating

**Triệu chứng**: Pod Grafana ở trạng thái `ContainerCreating` hơn 10 phút, event hiển thị `Pulling image "quay.io/kiwigrid/k8s-sidecar:2.7.3"`.

**Nguyên nhân**: Kind node worker2 không pull được image từ quay.io (network chậm/timeout). Image đã được pull bằng Docker host nhưng Kind dùng containerd riêng bên trong container, không share Docker cache.

**CMD sửa (cách 1 — pull trực tiếp trên Kind node)**:
```bash
docker exec faas-demo-worker2 crictl pull quay.io/kiwigrid/k8s-sidecar:2.7.3
kubectl --namespace mon delete pod monitoring-grafana-xxx
```

**CMD sửa (cách 2 — pre-pull toàn bộ image cần thiết)**:
```bash
# Pull trên từng node (control-plane, worker, worker2)
for node in faas-demo-control-plane faas-demo-worker faas-demo-worker2; do
  docker exec $node crictl pull quay.io/kiwigrid/k8s-sidecar:2.7.3
  docker exec $node crictl pull quay.io/prometheus-operator/prometheus-operator:v0.87.0
  docker exec $node crictl pull grafana/grafana:11.6.0
done
```

> **Lưu ý**: `kind load docker-image` bị lỗi digest trên 1 số image — cách `crictl pull` đáng tin cậy hơn.

### Kết quả cuối cùng

```bash
$ kubectl --namespace mon get pods
NAME                                                  READY   STATUS    AGE
monitoring-grafana-7bbc7479d7-kbrgb                   3/3     Running   2m12s
monitoring-kube-prometheus-operator-84f99b8df-h6npv   1/1     Running   5m35s
prometheus-monitoring-kube-prometheus-prometheus-0    2/2     Running   5m34s
```

### Port-forward Grafana

```bash
kubectl --namespace mon port-forward svc/monitoring-grafana 3000:80 &
curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/login
# Output: 200
```

- **URL**: http://localhost:3000
- **Username**: admin
- **Password**: admin

✅ **Done** — Prometheus + Grafana chạy, Grafana accessible tại localhost:3000

---

---

## 1.6 — Cấu hình Prometheus scrape OpenFaaS metrics

### Kiểm tra metrics endpoint

```bash
# OpenFaaS gateway expose metrics trên port 8082
kubectl -n openfaas exec deploy/gateway -c gateway -- wget -qO- http://localhost:8082/metrics | head -20
```

### Các metrics chính
- `gateway_function_invocation_total` — số lần function được gọi
- `gateway_function_invocation_started` — invocation started
- `gateway_functions_seconds` — histogram thời gian thực thi
- `gateway_service_count` — số replica đang chạy

### Thêm port 8082 vào service

```bash
# Service gateway chỉ có port 8080, cần thêm port 8082 (metrics)
kubectl -n openfaas patch svc gateway --type=json -p '[
  {"op": "add", "path": "/spec/ports/-",
   "value": {"name": "metrics", "port": 8082, "targetPort": 8082, "protocol": "TCP"}}
]'
```

### Tạo ServiceMonitor

File `infra/servicemonitor-openfaas.yaml`:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: openfaas-gateway
  namespace: mon
  labels:
    release: monitoring      # ← phải match serviceMonitorSelector của Prometheus
spec:
  namespaceSelector:
    matchNames:
      - openfaas
  selector:
    matchLabels:
      app: openfaas          # ← label thực tế của gateway service
      component: gateway
  endpoints:
    - port: metrics
      interval: 15s
      path: /metrics
```

```bash
kubectl apply -f infra/servicemonitor-openfaas.yaml
```

### ❌ Lỗi #9: ServiceMonitor không match — sai label selector

**CMD sửa**: `app: openfaas, component: gateway` (thay vì `app: gateway`)

### ❌ Lỗi #10: Thiếu label `release: monitoring`

**CMD sửa**: Thêm `labels: {release: monitoring}` vào ServiceMonitor metadata

### Verify

```bash
kubectl --namespace mon port-forward svc/prometheus-operated 9090:9090 &
curl -s http://localhost:9090/api/v1/targets | python3 -c "
import sys,json
d=json.load(sys.stdin)
for t in d['data']['activeTargets']:
  if 'openfaas' in t['labels'].get('namespace',''):
    print(f\"{t['labels']['job']} | {t['health']}\")"
# Output: gateway | up
```

✅ **Done** — Prometheus scrape OpenFaaS metrics mỗi 15s

---

## 1.7 — Import Grafana dashboard cho OpenFaaS

### Import dashboard từ Grafana.com (ID: 3434)

```bash
# Tải dashboard JSON
curl -s "https://grafana.com/api/dashboards/3434/revisions/latest/download" \
  -o /tmp/openfaas-dashboard.json

# Kiểm tra datasource trong Grafana
curl -s -u admin:admin http://localhost:3000/api/datasources
# → Prometheus (name=Prometheus, uid=prometheus)

# Import với datasource mapping
DASHBOARD_JSON=$(cat /tmp/openfaas-dashboard.json)
curl -s -X POST http://localhost:3000/api/dashboards/import \
  -H "Content-Type: application/json" \
  -u admin:admin \
  -d "{\"dashboard\": $DASHBOARD_JSON, \"overwrite\": true,
       \"inputs\": [{\"name\": \"DS_FAAS\", \"type\": \"datasource\",
                     \"pluginId\": \"prometheus\", \"value\": \"Prometheus\"}]}"
```

Kết quả:
- **Title**: OpenFaaS Serverless Dashboard
- **URL**: http://localhost:3000/d/de2846aa-0074-4eae-9c34-1505259bd799/openfaas-serverless-dashboard

### ❌ Lỗi #11: Dashboard ID 3438 không tồn tại

**Fix**: Dùng ID đúng là **3434**.

✅ **Done** — Dashboard imported

---

## Tổng kết Step 1

| # | Task | Status | Ghi chú |
|---|------|--------|---------|
| 1.1 | Kind cluster `faas-demo` | ✅ Done | 3 node, K8s v1.36.1 |
| 1.2 | Cài OpenFaaS | ✅ Done | Helm chart, 4 lỗi đã fix |
| 1.3 | Deploy function test | ✅ Done | `figlet` từ store |
| 1.4 | Gọi function test | ✅ Done | ASCII art output đúng |
| 1.5 | Cài Prometheus + Grafana | ✅ Done | namespace `mon`, 4 lỗi đã fix |
| 1.6 | Cấu hình Prometheus scrape OpenFaaS | ✅ Done | ServiceMonitor, port 8082, 2 lỗi đã fix |
| 1.7 | Import Grafana dashboard | ✅ Done | Dashboard ID 3434, 1 lỗi đã fix |

### Files được tạo trong Step 1

| File | Nội dung |
|------|----------|
| `infra/kind-config.yaml` | Config Kind cluster (3 node, port mappings) |
| `infra/openfaas-password.txt` | Password admin OpenFaaS (lấy từ K8s secret) |
| `infra/prometheus-values.yaml` | Config Prometheus + Grafana cho Kind |
| `infra/servicemonitor-openfaas.yaml` | ServiceMonitor để Prometheus scrape OpenFaaS |

### ⚠️ Lưu ý sau khi clear session

```bash
# Reconnect vào Kind cluster
export KUBECONFIG=~/.kube/config
kubectl config use-context kind-faas-demo

# Port-forward (bắt buộc) — chạy background
kubectl -n openfaas port-forward svc/gateway 8080:8080 &
kubectl --namespace mon port-forward svc/monitoring-grafana 3000:80 &

# Set env
export OPENFAAS_URL=http://127.0.0.1:8080
```

Và đảm bảo Docker Desktop đang chạy.

---

## 1.6 — Cấu hình Prometheus scrape OpenFaaS metrics
