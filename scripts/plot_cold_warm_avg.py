#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Bieu do cold vs warm CHI HIEN TRUNG BINH (khong mo ngoac gia tri tho).
# Giu dung style anh cu (nhan gon tren cot, thang log, khong error bar).
# So lieu doc truc tiep tu models/cold_warm_samples.csv (10 lan do lai, fn-heavy,
# theo dung retry-loop trong report/DEMO-RUNBOOK.md §3) -> chart luon khop du lieu.
# Chay tai goc repo:  venv/bin/python3 scripts/plot_cold_warm_avg.py
import csv, statistics as st, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

CSV = "models/cold_warm_samples.csv"
OUT = sys.argv[1] if len(sys.argv) > 1 else "models/cold_warm_compare_avg.png"

rows = list(csv.DictReader(open(CSV)))
warm = [float(r["value_s"]) * 1000 for r in rows if r["metric"].startswith("warm_") and r["http"] == "200"]
cold = [float(r["value_s"]) * 1000 for r in rows if r["metric"] == "cold_total" and r["http"] == "200" and int(r["retries"]) > 0]
wm, cm = st.mean(warm), st.mean(cold)          # ms

labels = ["Warm call", "Cold start\n(tổng trễ client)"]
values = [wm, cm]
notes = [f"~{wm:.1f}ms", f"~{cm/1000:.2f}s"]
colors = ["#2d7a2d", "#b03a3a"]

fig, ax = plt.subplots(figsize=(7.5, 4.6))
bars = ax.bar(labels, values, color=colors, width=0.55, zorder=3)
ax.set_yscale("log")
ax.set_ylabel("Độ trễ (ms, thang log)", fontsize=11)
ax.set_title("Cold Start vs. Warm Start — trung bình 10 lần đo (fn-heavy)",
             fontsize=12.5, fontweight="bold")
ax.grid(axis="y", which="both", color="#e5e5e5", zorder=0)
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

for bar, note in zip(bars, notes):
    ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() * 1.15, note,
            ha="center", fontsize=11, fontweight="600")

ax.set_ylim(1, 4000)
fig.tight_layout()
fig.savefig(OUT, dpi=160)
print("saved", OUT)
print(f"warm mean={wm:.2f}ms (N={len(warm)}) | cold mean={cm:.2f}ms={cm/1000:.3f}s (N={len(cold)})")
