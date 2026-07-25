import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

acc = pd.read_csv("models/model_comparison.csv")
acc["model"] = acc["model"].str.replace(" Test", "", regex=False)
acc = acc.set_index("model").loc[["Naive", "ARIMA", "GBoost", "LSTM"]].reset_index()

strat = pd.read_csv("data/evaluation/summary.csv")
order = ["gboost", "lstm", "arima", "no-pre-warm", "keep-alive"]
strat = strat.set_index("strategy").loc[order].reset_index()
name_map = {"gboost": "GBoost", "lstm": "LSTM", "arima": "ARIMA", "no-pre-warm": "No-pre-warm", "keep-alive": "Keep-alive"}

fig, ax = plt.subplots(figsize=(9, 7.2))
ax.set_xlim(0, 9)
ax.set_ylim(0, 7.2)
ax.axis("off")

def header(x, y, w, text, color):
    ax.add_patch(FancyBboxPatch((x, y), w, 0.42, boxstyle="round,pad=0.02,rounding_size=0.05",
                                 facecolor=color, edgecolor="none", zorder=2))
    ax.text(x + 0.15, y + 0.21, text, va="center", fontsize=12, fontweight="700", color="white", zorder=3)

def row(x, y, w, cols, widths, fc, ec, bold_last=False, lw=1.0):
    ax.add_patch(plt.Rectangle((x, y), w, 0.46, facecolor=fc, edgecolor=ec, linewidth=lw, zorder=2))
    cx = x
    for c, cw, align in cols:
        tx = cx + (cw - 0.1 if align == "right" else 0.15)
        ha = "right" if align == "right" else "left"
        fw = "700" if bold_last else "500"
        ax.text(tx, y + 0.23, c, va="center", ha=ha, fontsize=10.5, fontweight=fw, zorder=3)
        cx += cw

# --- Table 1: R^2 ---
y = 6.55
header(0.3, y, 8.4, "Độ chính xác dự đoán — R² (Azure Functions Trace, test set)", "#1a3a6e")
y -= 0.5
col_w1 = [4.2, 4.2]
hdr_cols = [("Model", col_w1[0], "left"), ("R²", col_w1[1], "right")]
ax.add_patch(plt.Rectangle((0.3, y), 8.4, 0.4, facecolor="#eef2f8", edgecolor="#1a3a6e", linewidth=1.0, zorder=2))
cx = 0.3
for c, cw, align in hdr_cols:
    ha = "right" if align == "right" else "left"
    tx = cx + (cw - 0.1 if align == "right" else 0.15)
    ax.text(tx, y + 0.2, c, va="center", ha=ha, fontsize=10, fontweight="700", color="#1a3a6e", zorder=3)
    cx += cw
y -= 0.4

for _, r in acc.iterrows():
    is_best = r["model"] == "LSTM"
    fc = "#f3faf3" if is_best else "white"
    ec = "#2d7a2d" if is_best else "#ddd"
    row(0.3, y, 8.4, [(r["model"], col_w1[0], "left"), (f"{r['R2']:.3f}", col_w1[1], "right")],
        col_w1, fc, ec, bold_last=is_best, lw=1.4 if is_best else 0.8)
    y -= 0.46

# --- Table 2: CLS / replicas / p95 ---
y -= 0.35
header(0.3, y, 8.4, "Hiệu quả vận hành theo strategy (trung bình 4 workload)", "#7a4a0a")
y -= 0.5
col_w2 = [2.6, 2.0, 2.0, 1.8]
hdr2 = [("Strategy", col_w2[0], "left"), ("CLS ↓", col_w2[1], "right"), ("Replicas", col_w2[2], "right"), ("p95 (ms)", col_w2[3], "right")]
ax.add_patch(plt.Rectangle((0.3, y), 8.4, 0.4, facecolor="#fff7ec", edgecolor="#7a4a0a", linewidth=1.0, zorder=2))
cx = 0.3
for c, cw, align in hdr2:
    ha = "right" if align == "right" else "left"
    tx = cx + (cw - 0.1 if align == "right" else 0.15)
    ax.text(tx, y + 0.2, c, va="center", ha=ha, fontsize=10, fontweight="700", color="#7a4a0a", zorder=3)
    cx += cw
y -= 0.4

for _, r in strat.iterrows():
    name = name_map[r["strategy"]]
    is_best = r["strategy"] == "lstm"
    fc = "#f3faf3" if is_best else "white"
    ec = "#2d7a2d" if is_best else "#ddd"
    row(0.3, y, 8.4,
        [(name, col_w2[0], "left"), (f"{r['avg_cls']:.3f}", col_w2[1], "right"),
         (f"{r['avg_replicas']:.1f}", col_w2[2], "right"), (f"{r['avg_p95']:.2f}", col_w2[3], "right")],
        col_w2, fc, ec, bold_last=is_best, lw=1.4 if is_best else 0.8)
    y -= 0.46

ax.text(0.3, y - 0.15, "CLS thấp hơn = cân bằng latency/chi phí tốt hơn. Hàng xanh = LSTM (mô hình trọng tâm của đồ án).",
        fontsize=8.5, color="#666", style="italic")

fig.suptitle("Kết quả định lượng — R² mô hình & CLS chiến lược (v2, sau khi sửa công thức scale)", fontsize=13.5, fontweight="bold", y=0.995)
fig.tight_layout()
fig.savefig("models/r2_cls_table_v2.png", dpi=160, bbox_inches="tight")
print("saved models/r2_cls_table_v2.png")
