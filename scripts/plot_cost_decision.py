import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

fig, ax = plt.subplots(figsize=(9.5, 4.6))
ax.set_xlim(0, 9.5)
ax.set_ylim(0, 4.6)
ax.axis("off")

def box(x, y, w, h, label, fc, ec, fs=11):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.08",
                                 linewidth=1.4, edgecolor=ec, facecolor=fc, zorder=2))
    ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=fs, fontweight="600", zorder=3)

def arrow(x1, y1, x2, y2, color="#444"):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=14,
                                  linewidth=1.3, color=color, zorder=1))

# main pipeline (top row)
y_main = 3.0
box(0.3, y_main, 1.5, 0.9, "ŷ\n(LSTM predict)", "#eef2f8", "#5b6b8c")
arrow(1.8, y_main + 0.45, 2.15, y_main + 0.45)
box(2.15, y_main, 1.6, 0.9, "× 1.2\n(safety factor)", "#fff7ec", "#c97a1a")
arrow(3.75, y_main + 0.45, 4.1, y_main + 0.45)
box(4.1, y_main, 2.1, 0.9, "clamp(1,\nWmax × 3)", "#fdf2f2", "#b03a3a", fs=10.5)
arrow(6.2, y_main + 0.45, 6.55, y_main + 0.45)
box(6.55, y_main, 2.5, 0.9, "target_total\n→ phân bổ 60/30/10%", "#f3faf3", "#2d7a2d", fs=10)

# safety cap box below, connecting to clamp box
arrow(5.15, y_main, 5.15, 2.15, color="#b03a3a")
ax.add_patch(FancyBboxPatch((2.85, 0.92), 4.6, 1.18, boxstyle="round,pad=0.05,rounding_size=0.08",
                             linewidth=1.3, edgecolor="#b03a3a", facecolor="#fff", linestyle="dashed", zorder=2))
ax.text(5.15, 1.76, "Ngưỡng an toàn", ha="center", fontsize=10.5, fontweight="700", color="#8e2a2a")
ax.text(5.15, 1.38, "Wmax = 3 / hàm", ha="center", fontsize=9.5, color="#555")
ax.text(5.15, 1.10, "hard cap ≤ 5 pod (K8s API)", ha="center", fontsize=9.5, color="#555")

# CLS box at bottom
ax.set_ylim(-0.15, 4.6)
ax.add_patch(FancyBboxPatch((0.3, 0.05), 9.0, 0.6, boxstyle="round,pad=0.05,rounding_size=0.08",
                             linewidth=1.2, edgecolor="#888", facecolor="#fafafa", zorder=2))
ax.text(4.8, 0.35, "Tối ưu hoá CLS = α · latency_score + (1−α) · cost_score     (α = 0.7)",
        ha="center", fontsize=10.5, fontweight="600", color="#333", zorder=3)

fig.suptitle("Cost-Aware Decision — Chiến lược Pre-warm dựa trên chi phí", fontsize=13, fontweight="bold", y=0.99)
fig.tight_layout()
fig.savefig("models/cost_decision_flow.png", dpi=160, bbox_inches="tight")
print("saved models/cost_decision_flow.png")
