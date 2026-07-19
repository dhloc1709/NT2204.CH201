import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

labels = [
    ("Input\n(12, 26)", "#eef2f8", "#5b6b8c"),
    ("LSTM\n64 units", "#fdf2f2", "#b03a3a"),
    ("Dropout\n0.2", "#f5f5f5", "#888"),
    ("LSTM\n32 units", "#fdf2f2", "#b03a3a"),
    ("Dropout\n0.2", "#f5f5f5", "#888"),
    ("Dense 16\n(ReLU)", "#fff7ec", "#c97a1a"),
]

box_w, box_h, gap, margin = 1.2, 1.15, 0.35, 0.4
n = len(labels)
step = box_w + gap
total_w = n * box_w + (n - 1) * gap
xlim = total_w + 2 * margin
y0 = 1.0

fig, ax = plt.subplots(figsize=(xlim, 3.4))
ax.set_xlim(0, xlim)
ax.set_ylim(0, 3.4)
ax.axis("off")

xs = [margin + i * step for i in range(n)]

for (label, fc, ec), x in zip(labels, xs):
    ax.add_patch(FancyBboxPatch((x, y0), box_w, box_h, boxstyle="round,pad=0.06,rounding_size=0.08",
                                 linewidth=1.4, edgecolor=ec, facecolor=fc, zorder=2))
    ax.text(x + box_w / 2, y0 + box_h / 2, label, ha="center", va="center", fontsize=10.5, fontweight="600", zorder=3)

for x in xs[:-1]:
    ax.add_patch(FancyArrowPatch((x + box_w, y0 + box_h / 2), (x + step, y0 + box_h / 2),
                                  arrowstyle="-|>", mutation_scale=14, linewidth=1.3, color="#444", zorder=1))

last_cx = xs[-1] + box_w / 2
ax.text(last_cx, y0 + box_h + 0.4, "Output: dự đoán\ninvocation 5p tới", ha="center", fontsize=9, color="#555")
ax.annotate("", xy=(last_cx, y0 + box_h + 0.32), xytext=(last_cx, y0 + box_h + 0.02),
            arrowprops=dict(arrowstyle="-|>", color="#444", linewidth=1.3))

ax.text(xlim / 2, 0.4, "36,641 tham số huấn luyện · Adam (lr=1e-3) · Early Stopping",
        ha="center", fontsize=10, color="#555")

fig.suptitle("Kiến trúc mạng LSTM", fontsize=13, fontweight="bold", y=0.98)
fig.tight_layout()
fig.savefig("models/lstm_architecture.png", dpi=160, bbox_inches="tight")
print("saved models/lstm_architecture.png")
