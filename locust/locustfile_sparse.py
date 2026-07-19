"""
Sparse workload: traffic thưa thớt, ngẫu nhiên
Trung bình ~5 req/phút, Poisson pattern
Mô phỏng: internal tool, admin panel, low-traffic service
"""
from locust import HttpUser, task, between, LoadTestShape
import random

class ServerlessUser(HttpUser):
    # Thời gian chờ lớn → sparse traffic
    # Trung bình 5 req/phút = mỗi user chờ ~12s giữa các request
    wait_time = between(8, 16)

    @task(6)
    def call_light(self):
        self.client.post("/function/fn-light",
            json={"message": "sparse_test"},
            headers={"Content-Type": "application/json"})

    @task(3)
    def call_medium(self):
        self.client.post("/function/fn-medium",
            json={"values": [random.randint(1, 100) for _ in range(20)]},
            headers={"Content-Type": "application/json"})

    @task(1)
    def call_heavy(self):
        self.client.post("/function/fn-heavy",
            json={"size": 50},
            headers={"Content-Type": "application/json"})


class SparseShape(LoadTestShape):
    """Cố định 5 users suốt thực nghiệm, không cyclical (khác bursty/periodic/
    diurnal). Định nghĩa Shape rõ ràng (thay vì chỉ dựa vào --users CLI) để
    immune với run_experiment.py, vốn luôn gọi locust với --users 20 cho mọi
    workload -- nếu không có Shape, sparse sẽ chạy với 20 user, không còn
    thưa thớt như thiết kế (~5 req/phút) nữa."""
    users = 5
    spawn_rate = 1

    def tick(self):
        return (self.users, self.spawn_rate)
