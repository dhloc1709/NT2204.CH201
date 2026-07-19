import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

d = json.load(open("data/features/scaler_params.json"))
names = d["X"]["feature_names"]
assert len(names) == 26

groups = [
    ("Raw & Cyclic Time Features (8)", "#1a3a6e", "#f0f5ff", names[0:8]),
    ("Lag Values (12)", "#7a4a0a", "#fff7ec", names[8:20]),
    ("Rolling Statistics (5)", "#1a4f1a", "#f3faf3", names[20:25]),
    ("Idle State (1)", "#8e2a2a", "#fdf2f2", names[25:26]),
]

fig, ax = plt.subplots(figsize=(9, 5.6))
ax.set_xlim(0, 9)
ax.set_ylim(0, 5.6)
ax.axis("off")

y = 5.3
for title, ec, fc, items in groups:
    ax.text(0.15, y, title, fontsize=12, fontweight="700", color=ec, va="top")
    y -= 0.38
    # wrap chips
    x = 0.15
    row_h = 0.36
    for item in items:
        w = 0.16 * len(item) + 0.35
        if x + w > 8.85:
            x = 0.15
            y -= row_h
        ax.add_patch(plt.Rectangle((x, y - 0.28), w, 0.30, facecolor=fc, edgecolor=ec, linewidth=1.1, zorder=2))
        ax.text(x + w / 2, y - 0.13, item, ha="center", va="center", fontsize=9.5, fontfamily="monospace", zorder=3)
        x += w + 0.12
    y -= row_h + 0.22

fig.suptitle("26 Input Features per Timestep", fontsize=14, fontweight="bold", y=0.99)
fig.tight_layout()
fig.savefig("models/feature_table.png", dpi=160, bbox_inches="tight")
print("saved models/feature_table.png")
