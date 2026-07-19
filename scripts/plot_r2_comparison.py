import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

df = pd.read_csv("models/model_comparison.csv")
df["model"] = df["model"].str.replace(" Test", "", regex=False)
order = ["Naive", "ARIMA", "GBoost", "LSTM"]
df = df.set_index("model").loc[order].reset_index()

colors = ["#b03a3a" if v < 0 else ("#c97a1a" if v < 0.7 else "#2d7a2d") for v in df["R2"]]

fig, ax = plt.subplots(figsize=(7, 4.5))
bars = ax.bar(df["model"], df["R2"], color=colors, width=0.55, zorder=3)

ax.axhline(0, color="#888", linewidth=1, zorder=1)
ax.set_ylabel("R² (test set)", fontsize=12)
ax.set_title("So sánh độ chính xác dự đoán — Azure Functions Trace", fontsize=13, fontweight="bold")
ax.set_ylim(-1.0, 1.0)
ax.grid(axis="y", color="#e5e5e5", zorder=0)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

for bar, v in zip(bars, df["R2"]):
    y = v + 0.04 if v >= 0 else v - 0.08
    ax.text(bar.get_x() + bar.get_width() / 2, y, f"{v:.3f}", ha="center", fontsize=11, fontweight="600")

fig.tight_layout()
fig.savefig("models/r2_comparison.png", dpi=160)
print("saved models/r2_comparison.png")
