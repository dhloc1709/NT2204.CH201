"""
Bursty workload: 10 phút idle → 2 phút burst (100 users) → lặp lại
Mô phỏng: traffic đột biến như flash sale, live event
"""
from locust import HttpUser, task, between, LoadTestShape
import random

class ServerlessUser(HttpUser):
    # Phân phối: light 60%, medium 30%, heavy 10%
    wait_time = between(0.1, 0.5)  # trong burst, request liên tục

    @task(6)
    def call_light(self):
        self.client.post("/function/fn-light",
            json={"message": "burst_test"},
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


class BurstyShape(LoadTestShape):
    """
    Chu kỳ 12 phút:
    - 10 phút: 0 users (idle)
    - 2 phút: 100 users (burst)
    """
    cycle_duration = 12 * 60  # 12 phút
    idle_duration = 10 * 60   # 10 phút idle
    burst_users = 100
    burst_spawn_rate = 20

    def tick(self):
        run_time = self.get_run_time()
        phase_time = run_time % self.cycle_duration

        if phase_time < self.idle_duration:
            # Idle phase: 0 users
            return (0, 0)
        else:
            # Burst phase: 100 users trong 2 phút
            return (self.burst_users, self.burst_spawn_rate)
