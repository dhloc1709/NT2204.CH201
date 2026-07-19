import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

np.random.seed(7)
n_steps, n_feat = 12, 26
data = np.random.rand(n_steps, n_feat)

fig, ax = plt.subplots(figsize=(8.5, 4.2))
im = ax.imshow(data, cmap="Blues", aspect="auto", vmin=0, vmax=1.3)

ax.set_xlabel("26 đặc trưng / timestep  (thời gian tuần hoàn · lag · rolling stats · idle steps)", fontsize=10)
ax.set_ylabel("12 bước thời gian\n(60 phút lịch sử)", fontsize=10)
ax.set_title("Input tensor đưa vào LSTM — shape (12, 26)", fontsize=13, fontweight="bold")

ax.set_xticks(range(0, n_feat, 5))
ax.set_yticks(range(n_steps))
ax.set_yticklabels([f"t-{n_steps-1-i}" if i < n_steps - 1 else "t (hiện tại)" for i in range(n_steps)], fontsize=8)

for spine in ax.spines.values():
    spine.set_visible(False)
ax.tick_params(length=0)

cbar = fig.colorbar(im, ax=ax, fraction=0.035, pad=0.03)
cbar.set_label("giá trị sau MinMaxScaler [0,1]", fontsize=9)
cbar.ax.tick_params(labelsize=8)

fig.tight_layout()
fig.savefig("models/input_tensor.png", dpi=160, bbox_inches="tight")
print("saved models/input_tensor.png")
