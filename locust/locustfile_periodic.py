"""
Periodic workload: mỗi 15 phút có 1 đợt 50 users trong 5 phút
Mô phỏng: cron job, batch processing định kỳ
"""
from locust import HttpUser, task, between, LoadTestShape
import random

class ServerlessUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task(6)
    def call_light(self):
        self.client.post("/function/fn-light",
            json={"message": "periodic_test"},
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


class PeriodicShape(LoadTestShape):
    """
    Chu kỳ 15 phút:
    - 10 phút: 0 users
    - 5 phút: 50 users
    """
    cycle_duration = 15 * 60
    idle_duration = 10 * 60
    active_users = 50
    spawn_rate = 10

    def tick(self):
        run_time = self.get_run_time()
        phase_time = run_time % self.cycle_duration

        if phase_time < self.idle_duration:
            return (0, 0)
        else:
            return (self.active_users, self.spawn_rate)
