import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# real measurements, sourced from report.tex (Sec. Hạn chế / Hiệu quả giảm Cold Start, dòng 505-509)
labels = ["Warm call", "Cold start\n(container-init)", "Cold start\n(tổng trễ client)"]
values = [7, 467, 1850]  # ms
notes = ["~7ms", "~467ms\n(418/516ms)", "~1.85s\n(1.94s/1.77s)"]
colors = ["#2d7a2d", "#c97a1a", "#b03a3a"]

fig, ax = plt.subplots(figsize=(7.5, 4.6))
bars = ax.bar(labels, values, color=colors, width=0.55, zorder=3)
ax.set_yscale("log")
ax.set_ylabel("Độ trễ (ms, thang log)", fontsize=11)
ax.set_title("Cold Start vs. Warm Start — đo thực tế (retry-loop, fn-heavy)", fontsize=12.5, fontweight="bold")
ax.grid(axis="y", which="both", color="#e5e5e5", zorder=0)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

for bar, note in zip(bars, notes):
    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() * 1.15, note,
            ha="center", fontsize=10, fontweight="600")

ax.set_ylim(1, 4000)
fig.tight_layout()
fig.savefig("models/cold_warm_compare.png", dpi=160)
print("saved models/cold_warm_compare.png")
