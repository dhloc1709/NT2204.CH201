"""
Sparse workload: traffic thưa thớt, ngẫu nhiên
Trung bình ~5 req/phút, Poisson pattern
Mô phỏng: internal tool, admin panel, low-traffic service
"""
from locust import HttpUser, task, between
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


# Sparse workload dùng config mặc định của Locust
# Chạy với: locust -f locustfile_sparse.py --users 5 --spawn-rate 1
# (5 users, mỗi user chờ 8-16s → ~5 req/phút)
