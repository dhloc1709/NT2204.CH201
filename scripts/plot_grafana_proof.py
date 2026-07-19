"""Trích dữ liệu LIVE từ Prometheus (đúng thứ Grafana đang vẽ) và render lại 3 panel
của dashboard Cách A làm bằng chứng end-to-end. Không phải dữ liệu bịa — query thẳng
Prometheus tại thời điểm chạy scheduler + locust thật."""
import time
import requests
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from datetime import datetime

PROM = "http://localhost:9090"
END = time.time()
START = END - 12 * 60  # 12 phút gần nhất
STEP = 15


def qrange(expr):
    r = requests.get(f"{PROM}/api/v1/query_range",
                     params={"query": expr, "start": START, "end": END, "step": STEP}, timeout=10)
    res = r.json()["data"]["result"]
    if not res:
        return [], []
    vals = res[0]["values"]
    ts = [datetime.fromtimestamp(float(t)) for t, _ in vals]
    ys = [float(v) for _, v in vals]
    return ts, ys


fig, axes = plt.subplots(3, 1, figsize=(10, 9), height_ratios=[2, 1, 1])

# Panel 1: predicted vs actual
t1, pred = qrange("lstm_predicted_invocations")
t2, act = qrange("lstm_actual_invocations")
ax = axes[0]
ax.plot(t2, act, color="#f59e0b", lw=2, label="Actual (quan sát)")
ax.plot(t1, pred, color="#3b82f6", lw=2, label="Predicted (ŷ, LSTM)")
ax.fill_between(t1, pred, color="#3b82f6", alpha=0.08)
ax.set_title("Predicted vs Actual Invocations — dữ liệu LIVE từ Prometheus", fontweight="bold")
ax.set_ylabel("inv / 5min")
ax.legend(loc="upper left")
ax.grid(alpha=0.3)

# Panel 2: target vs current replicas
t3, tgt = qrange("scheduler_target_replicas")
t4, cur = qrange("scheduler_current_replicas")
ax = axes[1]
ax.step(t3, tgt, where="post", color="#b03a3a", lw=2, label="Target")
ax.step(t4, cur, where="post", color="#2d7a2d", lw=2, label="Current")
ax.set_title("Target vs Current Warm Replicas", fontweight="bold")
ax.set_ylabel("replicas")
ax.legend(loc="upper left")
ax.grid(alpha=0.3)

# Panel 3: CLS
t5, cls = qrange("scheduler_cls")
ax = axes[2]
ax.plot(t5, cls, color="#22c55e", lw=2)
ax.fill_between(t5, cls, color="#22c55e", alpha=0.15)
ax.set_title("Cost-Latency Score (online)", fontweight="bold")
ax.set_ylabel("CLS")
ax.set_ylim(0, 1)
ax.grid(alpha=0.3)

for ax in axes:
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))

stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
fig.suptitle(f"Demo Grafana Cách A — end-to-end run @ {stamp}  (scheduler LSTM + locust diurnal)",
             fontsize=12, fontweight="bold", y=0.995)
fig.tight_layout()
fig.savefig("models/grafana_demo_proof.png", dpi=150, bbox_inches="tight")
print(f"saved models/grafana_demo_proof.png | predicted pts={len(pred)} actual pts={len(act)}")
print(f"  last predicted={pred[-1]:.0f}  last actual={act[-1]:.0f}" if pred and act else "  NO DATA")
