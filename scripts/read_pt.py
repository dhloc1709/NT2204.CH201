#!/usr/bin/env python3
"""Đọc metadata trong 1 file .pt: python3 scripts/read_pt.py models/ten_file.pt"""
import sys
import torch

path = sys.argv[1]
ck = torch.load(path, map_location="cpu", weights_only=False)

if isinstance(ck, dict):
    for k, v in ck.items():
        if k == "model_state_dict":
            print(f"{k}: <trọng số mạng, {len(v)} tensor, không in ra>")
        else:
            print(f"{k}: {v}")
else:
    print(f"File không phải dict, mà là: {type(ck)}")
