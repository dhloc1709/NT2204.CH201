"""
Sinh synthetic local data từ Azure trace với scale nhỏ hơn (~100x),
mô phỏng môi trường local Kind + OpenFaaS.

Cách tiếp cận:
  1. Load Azure invocation time series
  2. Scale xuống ~1/100 (từ ~3M → ~30K avg)
  3. Thêm noise để mô phỏng biến động thực tế
  4. Tạo 4 biến thể tương ứng 4 workload patterns
  5. Merge với real local data đã thu thập

Output: data/local/synthetic_invocations_5min.parquet (~400+ rows)
"""
import numpy as np
import pandas as pd
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import FILE_AZURE_5MIN, DIR_LOCAL

OUT_FILE = DIR_LOCAL / "synthetic_invocations_5min.parquet"


def load_azure():
    """Load Azure time series."""
    df = pd.read_parquet(FILE_AZURE_5MIN)
    return df["invocations_5min"].values


def scale_down(series, target_avg, noise_std=0.15):
    """Scale time series xuống target average + noise."""
    current_avg = np.mean(series)
    scale_factor = target_avg / current_avg
    scaled = series * scale_factor
    # Thêm Gaussian noise để mô phỏng biến động local
    noise = np.random.normal(0, target_avg * noise_std, len(scaled))
    scaled = np.maximum(0, scaled + noise)
    return scaled


def apply_bursty_pattern(series, segment_len=144):
    """Mô phỏng bursty: xen kẽ idle dài + burst ngắn."""
    result = series.copy()
    for i in range(0, len(result), segment_len * 3):
        # Idle phase
        result[i:i + segment_len * 2] *= 0.05  # gần như 0
        # Burst phase (để nguyên hoặc tăng)
    return result


def apply_periodic_pattern(series, segment_len=180):
    """Mô phỏng periodic: batch đều đặn."""
    result = series.copy()
    for i in range(0, len(result), segment_len):
        # Mỗi chu kỳ: 1/3 active, 2/3 idle
        result[i + segment_len//3:i + segment_len] *= 0.05
    return result


def apply_diurnal_pattern(series):
    """Mô phỏng diurnal: cao ngày, thấp đêm."""
    result = series.copy()
    # Giả định mỗi 288 points = 1 ngày (288 × 5ph = 24h)
    day_len = 288
    for start in range(0, len(result), day_len):
        end = min(start + day_len, len(result))
        day_segment = slice(start, end)
        seg_len = end - start
        # Tạo envelope: thấp đầu/cuối, cao giữa
        envelope = 0.3 + 0.7 * np.sin(np.linspace(0, np.pi, seg_len))
        result[day_segment] *= envelope
    return result


def apply_sparse_pattern(series):
    """Mô phỏng sparse: thưa thớt, ngẫu nhiên."""
    result = series.copy()
    # Giảm 80% giá trị về gần 0
    mask = np.random.random(len(result)) < 0.8
    result[mask] *= np.random.uniform(0, 0.1, mask.sum())
    return result


def generate_all():
    """Sinh 4 biến thể synthetic data."""
    azure = load_azure()
    print(f"Azure data: {len(azure)} rows, avg={azure.mean():.0f}")

    # Target scale cho local (~10K-50K inv/5min dựa trên data thực tế đã thu)
    TARGET_AVG = 25000

    records = []
    patterns = [
        ("bursty", apply_bursty_pattern),
        ("periodic", apply_periodic_pattern),
        ("diurnal", apply_diurnal_pattern),
        ("sparse", apply_sparse_pattern),
    ]

    for name, pattern_fn in patterns:
        scaled = scale_down(azure, TARGET_AVG)
        patterned = pattern_fn(scaled)

        # Tạo DataFrame với timestamp
        minutes = pd.date_range(start="2026-06-21", periods=len(patterned), freq="5min")
        df = pd.DataFrame({
            "timestamp": minutes,
            "invocations_5min": patterned,
            "workload": name,
            "source": "synthetic",
        })
        records.append(df)
        print(f"  {name}: {len(df)} rows, avg={patterned.mean():.0f}, "
              f"max={patterned.max():.0f}")

    # Merge
    combined = pd.concat(records, ignore_index=True)
    combined.to_parquet(OUT_FILE)
    print(f"\nSaved {len(combined)} rows → {OUT_FILE}")
    return combined


if __name__ == "__main__":
    np.random.seed(42)
    generate_all()
