# Hàm Heavy: torch, cold start ~1s
import json
import torch

def handle(event, context):
    try:
        body = json.loads(event.body) if event.body else {"size": 1000}
    except json.JSONDecodeError:
        body = {"size": 1000}

    size = min(int(body.get("size", 1000)), 5000)
    x = torch.randn(size, size)
    y = torch.randn(size, size)
    z = torch.matmul(x, y)

    result = {
        "function": "fn-heavy",
        "shape": list(z.shape),
        "mean": float(z.mean()),
        "std": float(z.std()),
        "device": str(x.device),
    }

    return result, 200, {"Content-Type": "application/json"}
