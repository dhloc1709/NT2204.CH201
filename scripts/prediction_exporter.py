#!/usr/bin/env python3
"""
Prometheus exporter cho output dự đoán của Scheduler (demo Grafana — Cách A).

Scheduler chạy trên HOST (ngoài cluster), còn Prometheus chạy TRONG Kind. Module
này mở một HTTP endpoint /metrics trên host (mặc định :9200) để Prometheus scrape
qua host.docker.internal (xem infra/prometheus-values.yaml -> additionalScrapeConfigs).

Chỉ export đúng những gì cần cho câu chuyện "predicted vs actual":
  - lstm_predicted_invocations : ŷ cho 5 phút tới (ngôi sao của demo)
  - lstm_actual_invocations    : invocation rate thật quan sát tại thời điểm dự đoán
  - scheduler_target_replicas  : target tổng sau cost-aware decision
  - scheduler_current_replicas : số replica warm hiện tại
  - scheduler_cls              : CLS online mỗi tick

An toàn: import prometheus_client được bọc try/except ở phía scheduler, nên nếu
thiếu thư viện thì scheduler vẫn chạy bình thường, chỉ không export.
"""
from prometheus_client import Gauge, start_http_server

_PRED = Gauge("lstm_predicted_invocations",
              "LSTM predicted invocations for the next 5-minute window")
_ACTUAL = Gauge("lstm_actual_invocations",
                "Actual invocation rate observed at prediction time")
_TARGET = Gauge("scheduler_target_replicas",
                "Target total warm replicas after cost-aware decision")
_CURRENT = Gauge("scheduler_current_replicas",
                 "Current total warm replicas across all functions")
_CLS = Gauge("scheduler_cls", "Cost-Latency Score (online, per-tick)")

_started = False


def start(port: int = 9200) -> None:
    """Mở /metrics một lần duy nhất. Gọi lại nhiều lần là no-op."""
    global _started
    if not _started:
        start_http_server(port)
        _started = True


def update(predicted=None, actual=None, target=None, current=None, cls=None) -> None:
    """Cập nhật các gauge; tham số nào None thì bỏ qua."""
    if predicted is not None:
        _PRED.set(float(predicted))
    if actual is not None:
        _ACTUAL.set(float(actual))
    if target is not None:
        _TARGET.set(float(target))
    if current is not None:
        _CURRENT.set(float(current))
    if cls is not None:
        _CLS.set(float(cls))


if __name__ == "__main__":
    # Chế độ self-test: phát giá trị giả dao động để xem trên Grafana mà không cần cluster.
    import math
    import time
    start(9200)
    print("Exporter self-test on :9200/metrics (Ctrl-C để dừng)")
    t = 0
    while True:
        actual = 120 + 60 * math.sin(t / 6.0)
        predicted = 0.5 * actual + 0.5 * (120 + 60 * math.sin((t + 1) / 6.0))
        update(predicted=predicted, actual=actual,
                target=min(9, max(1, int(predicted * 1.2))),
                current=6, cls=0.17)
        t += 1
        time.sleep(2)
