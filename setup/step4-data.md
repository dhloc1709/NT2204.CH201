# Step 4: Data Collection & Dataset

> **Ngày**: 2026-06-17

---

## 4.1 — Tải Azure Functions Trace 2019

```bash
curl -L -o data/azure/azurefunctions-dataset2019.tar.xz \
  "https://github.com/Azure/AzurePublicDataset/releases/download/dataset-functions-2019/azurefunctions_dataset2019_azurefunctions-dataset2019.tar.xz"
tar -xJf azurefunctions-dataset2019.tar.xz
```

**Kết quả**: 40 CSV files (136MB compressed):
- `invocations_per_function_md.anon.d01-14.csv` (14 files) — 1440 cột/phút/ngày
- `function_durations_percentiles.anon.d01-14.csv` (14 files)
- `app_memory_percentiles.anon.d01-12.csv` (12 files)

---

## 4.2 — Parser Azure dataset

Script: `scripts/parse_azure_dataset.py`

```bash
cd scripts && venv/bin/python parse_azure_dataset.py
```

**Kết quả**:
```
14 days, 20,160 minutes
Total invocations: 12,495,810,846
Avg: 619,831 invocations/min
→ 4,032 5-minute windows saved to data/processed/
```

**Files output**:
- `data/processed/azure_invocations_1min.parquet`
- `data/processed/azure_invocations_5min.parquet` (có thêm features: hour, day_of_week, is_weekend)

---

## 4.4 — Prometheus query script

Script: `scripts/query_prometheus.py`

```bash
# Đảm bảo Prometheus port-forward đang chạy
kubectl --namespace mon port-forward svc/prometheus-operated 9090:9090 &

# Query dữ liệu
cd scripts && venv/bin/python query_prometheus.py --hours 24 --step 60s
```

**Các metrics query**:
- `gateway_function_invocation_total` — invocation count
- `gateway_functions_seconds` — execution time histogram
- `gateway_service_count` — số replica

---

## 4.3 — Thu thập local data

### Real local data
```bash
cd scripts && ../venv/bin/python3 collect_local_data.py 3
```
→ 12 records, 4 workloads × 3 phút → `data/local/local_invocations.parquet`

### Synthetic local data (bổ sung)
```bash
cd scripts && ../venv/bin/python3 generate_synthetic_local.py
```
→ 16,128 synthetic rows, scale ~1/100 Azure, 4 workload patterns
→ `data/local/synthetic_invocations_5min.parquet`

## 4.5 — Merge & Fine-tune

```bash
cd scripts && ../venv/bin/python3 merge_and_finetune.py
```

**Kết quả**:
- Azure (4,032) + Synthetic (3,000) = 7,032 rows
- Fine-tune 20 epochs, loss: 0.0136 → 0.0032 (**-76.6%**)
- Model → `models/lstm_finetuned.pt`

---

## Dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install pandas pyarrow requests
```
