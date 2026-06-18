# Hàm Medium: numpy + pandas, cold start ~200ms
import json
import numpy as np
import pandas as pd

def handle(event, context):
    try:
        body = json.loads(event.body) if event.body else {"values": [1, 2, 3]}
    except json.JSONDecodeError:
        body = {"values": [1, 2, 3]}

    values = body.get("values", [1, 2, 3])
    series = pd.Series(values)
    stats = {
        "count": int(series.count()),
        "mean": float(series.mean()),
        "std": float(series.std()) if len(values) > 1 else 0.0,
        "min": float(series.min()),
        "p25": float(series.quantile(0.25)),
        "p50": float(series.median()),
        "p75": float(series.quantile(0.75)),
        "max": float(series.max()),
    }

    return {
        "function": "fn-medium",
        "stats": stats
    }, 200, {"Content-Type": "application/json"}
