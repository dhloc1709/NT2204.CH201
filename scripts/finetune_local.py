#!/usr/bin/env python3
"""Kiểm độ ổn định R² fine-tune local qua nhiều seed (test nhỏ → phải xem phân bố)."""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.optim as optim
from sklearn.preprocessing import MinMaxScaler

ROOT = Path("/Users/lapistia34/Coding/NT2204.CH201")
sys.path.insert(0, str(ROOT / "scripts"))
from feature_engineering import (add_time_features, add_lag_features,
                                 add_rolling_features, add_idle_features,
                                 WINDOW_SIZE, PREDICT_AHEAD)
from train_lstm import LSTMPredictor

TGT = "invocations_5min"
WORKLOADS = ["bursty", "periodic", "diurnal", "sparse"]

df = pd.read_csv(ROOT / "data/local/local_invocations_clean.csv", parse_dates=["real_timestamp"])
df = df.drop(columns=["timestamp"]).rename(columns={"invocations_per_5min": TGT, "real_timestamp": "timestamp"})
df["hour"] = df.timestamp.dt.hour
df["day_of_week"] = df.timestamp.dt.dayofweek
df["is_weekend"] = (df.day_of_week >= 5).astype(int)

frames = []
for w in WORKLOADS:
    sub = (df[df.workload == w].sort_values("timestamp")
           [["timestamp", TGT, "hour", "day_of_week", "is_weekend"]].reset_index(drop=True))
    sub = add_time_features(sub); sub = add_lag_features(sub, TGT)
    sub = add_rolling_features(sub, TGT); sub = add_idle_features(sub, TGT)
    frames.append(sub.dropna().reset_index(drop=True))
feat_all = pd.concat(frames, ignore_index=True)
fcols = [c for c in feat_all.columns if c not in ("timestamp", TGT)]
sx, sy = MinMaxScaler().fit(feat_all[fcols].values), MinMaxScaler().fit(feat_all[[TGT]].values)

Xw, yw = [], []
for fr in frames:
    Xs, ys = sx.transform(fr[fcols].values), sy.transform(fr[[TGT]].values)
    for i in range(len(fr) - WINDOW_SIZE - PREDICT_AHEAD + 1):
        Xw.append(Xs[i:i + WINDOW_SIZE]); yw.append(ys[i + WINDOW_SIZE + PREDICT_AHEAD - 1])
X = np.array(Xw, dtype=np.float32); y = np.array(yw, dtype=np.float32).squeeze(-1)

def r2(model, Xt, yt):
    model.eval()
    with torch.no_grad(): p = model(torch.tensor(Xt)).numpy()
    return 1 - np.sum((yt - p) ** 2) / np.sum((yt - yt.mean()) ** 2)

res = []
for seed in [0, 1, 2, 7, 42, 99, 123, 2024]:
    np.random.seed(seed); torch.manual_seed(seed)
    idx = np.random.permutation(len(X)); Xs_, ys_ = X[idx], y[idx]
    ntr = int(len(X) * 0.8)
    Xtr, ytr, Xte, yte = Xs_[:ntr], ys_[:ntr], Xs_[ntr:], ys_[ntr:]
    ck = torch.load(ROOT / "models/lstm_best.pt", map_location="cpu", weights_only=False)
    m = LSTMPredictor(ck["input_dim"]); m.load_state_dict(ck["model_state_dict"])
    r2b = r2(m, Xte, yte)
    opt = optim.Adam(m.parameters(), lr=1e-4); crit = torch.nn.MSELoss()
    m.train()
    for _ in range(80):
        opt.zero_grad(); crit(m(torch.tensor(Xtr)), torch.tensor(ytr)).backward(); opt.step()
    r2a = r2(m, Xte, yte)
    res.append((seed, r2b, r2a))
    print(f"seed {seed:4d}: R²  {r2b:+.3f} → {r2a:+.3f}")

arr = np.array([[r[1], r[2]] for r in res])
print(f"\nTRƯỚC: mean {arr[:,0].mean():+.3f} ± {arr[:,0].std():.3f}  (min {arr[:,0].min():+.3f}, max {arr[:,0].max():+.3f})")
print(f"SAU  : mean {arr[:,1].mean():+.3f} ± {arr[:,1].std():.3f}  (min {arr[:,1].min():+.3f}, max {arr[:,1].max():+.3f})")
print(f"test windows mỗi lần: {len(Xte)}")

# Lưu 1 model đại diện (seed 42) kèm metadata TRUNG THỰC (mean±std qua 8 seed)
np.random.seed(42); torch.manual_seed(42)
idx=np.random.permutation(len(X)); Xs_,ys_=X[idx],y[idx]; ntr=int(len(X)*0.8)
ck=torch.load(ROOT/"models/lstm_best.pt",map_location="cpu",weights_only=False)
m=LSTMPredictor(ck["input_dim"]); m.load_state_dict(ck["model_state_dict"])
opt=optim.Adam(m.parameters(),lr=1e-4); crit=torch.nn.MSELoss(); m.train()
for _ in range(80):
    opt.zero_grad(); crit(m(torch.tensor(Xs_[:ntr])),torch.tensor(ys_[:ntr])).backward(); opt.step()
torch.save({"model_state_dict":m.state_dict(),"input_dim":ck["input_dim"],"feature_names":fcols,
    "r2_before_mean_8seed":float(arr[:,0].mean()),"r2_before_std_8seed":float(arr[:,0].std()),
    "r2_test_mean_8seed":float(arr[:,1].mean()),"r2_test_std_8seed":float(arr[:,1].std()),
    "note":"fine-tuned on 168 clean local samples; report mean R2 over 8 seeds; r2_before_* = Azure model applied to local test, no fine-tune"},
    ROOT/"models/lstm_local_finetuned.pt")
print("saved representative model -> models/lstm_local_finetuned.pt")
