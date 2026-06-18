# Hàm Light: stdlib only, cold start ~10ms
import json
from datetime import datetime

def handle(event, context):
    try:
        body = json.loads(event.body) if event.body else {}
    except json.JSONDecodeError:
        body = {}

    result = {
        "function": "fn-light",
        "input": body,
        "processed_at": datetime.now().isoformat(),
        "message": f"Received {len(str(body))} bytes"
    }

    return result, 200, {"Content-Type": "application/json"}
