# Step 0: Cài đặt công cụ (from scratch)

> **Máy**: macOS Darwin (Apple Silicon), dùng Homebrew làm package manager
> **Ngày**: 2026-06-14 → 2026-06-15

---

## 0.1 — Docker

### Lệnh đã chạy

```bash
# Kiểm tra Docker daemon
docker info 2>&1 | head -20

# Kiểm tra phiên bản Docker CLI
docker version --format '{{.Client.Version}}' 2>&1
```

### Kết quả

```
Client Version: 29.1.2
Server Version: 29.1.2
OSType: linux
Docker Desktop running
```

### ❌ Lỗi & cách sửa

| Lỗi | Nguyên nhân | CMD sửa |
|-----|-------------|---------|
| `Cannot connect to the Docker daemon at unix:///Users/lapistia34/.docker/run/docker.sock. Is the docker daemon running?` | Docker Desktop chưa được mở (app icon whale chưa chạy) | **Thủ công**: Mở ứng dụng Docker Desktop từ Applications, đợi icon whale trên thanh menu chuyển sang màu xanh. Không có CLI command — phải mở app GUI. |

✅ **Done** — Docker CLI v29.1.2 + Docker Desktop running

---

## 0.2 — Kind (Kubernetes in Docker)

### Lệnh đã chạy

```bash
brew install kind
kind version
```

### Kết quả

```
kind v0.32.0 go1.26.3 darwin/arm64
```

Không có lỗi.

✅ **Done** — kind v0.32.0

---

## 0.3 — kubectl

### Lệnh đã chạy

```bash
# Kiểm tra xem đã có kubectl chưa
which kubectl 2>/dev/null && kubectl version --client --short 2>/dev/null || echo "kubectl chưa được cài"

# Cài kubectl qua brew
brew install kubernetes-cli

# Verify phiên bản
kubectl version --client
```

### ❌ Lỗi & cách sửa

| Lỗi | Nguyên nhân | CMD sửa |
|-----|-------------|---------|
| `error: unknown flag: --short` | Từ kubectl v1.36+, flag `--short` đã bị xóa hoàn toàn | Dùng lệnh: `kubectl version --client` (bỏ `--short`) |
| Có file `/usr/local/bin/kubectl` nhưng chạy bị lỗi | Binary cũ sót lại từ lần cài trước (không qua brew) | `brew install kubernetes-cli` → brew cài bản mới vào `/opt/homebrew/bin/kubectl`. PATH của brew ưu tiên hơn nên tự động dùng bản mới. |

### Kết quả

```
Client Version: v1.36.2
Kustomize Version: v5.8.1
```

✅ **Done** — kubectl v1.36.2

---

## 0.4 — Helm (K8s Package Manager)

### Lệnh đã chạy

```bash
brew install helm
helm version --short
```

### Kết quả

```
v4.2.1+gd591a19
```

Không có lỗi.

✅ **Done** — Helm v4.2.1

---

## 0.5 — faas-cli (OpenFaaS CLI)

### Lệnh đã chạy

```bash
brew install faas-cli
faas-cli version
```

### Kết quả

```
version: 0.18.8
```

Không có lỗi.

✅ **Done** — faas-cli v0.18.8

---

## 0.6 — Python

### Lệnh đã chạy

```bash
python3 --version
which python3
```

### Kết quả

```
Python 3.14.0
/opt/homebrew/bin/python3
```

Đã có sẵn, không cần cài thêm.

✅ **Done** — Python 3.14.0

---

## 0.7 — Locust (Load Testing)

### Lệnh đã chạy

```bash
pip3 install locust
```

### Kết quả

```
Successfully installed locust-2.34.0
```

Không có lỗi.

✅ **Done** — Locust v2.34.0

---

## Tổng kết Step 0

| # | Công cụ | Version | Cài bằng |
|---|---------|---------|----------|
| 0.1 | Docker Desktop | 29.1.2 | GUI app |
| 0.2 | Kind | 0.32.0 | brew |
| 0.3 | kubectl | 1.36.2 | brew |
| 0.4 | Helm | 4.2.1 | brew |
| 0.5 | faas-cli | 0.18.8 | brew |
| 0.6 | Python | 3.14.0 | Có sẵn |
| 0.7 | Locust | 2.34.0 | pip3 |

### Files được tạo trong Step 0

(Không có — step 0 chỉ cài tool, chưa tạo file config)
