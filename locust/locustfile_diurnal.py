"""
Diurnal workload: mô phỏng traffic theo chu kỳ ngày-đêm
- 9h-18h: 80 users (cao điểm)
- 18h-22h: 30 users (trung bình)
- 22h-9h: 10 users (thấp điểm)
"""
from locust import HttpUser, task, between, LoadTestShape
import random
from datetime import datetime

class ServerlessUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task(6)
    def call_light(self):
        self.client.post("/function/fn-light",
            json={"message": "diurnal_test"},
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


class DiurnalShape(LoadTestShape):
    """
    Traffic thay đổi theo giờ trong ngày:
    - 9h-18h: 80 users
    - 18h-22h: 30 users
    - 22h-9h: 10 users
    """
    spawn_rate = 10

    def tick(self):
        hour = datetime.now().hour
        if 9 <= hour < 18:
            users = 80
        elif 18 <= hour < 22:
            users = 30
        else:
            users = 10
        return (users, self.spawn_rate)
