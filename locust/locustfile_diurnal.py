"""
Diurnal workload: mô phỏng traffic theo chu kỳ ngày-đêm
- 9h-18h: 80 users (cao điểm, 9/24 ngày)
- 18h-22h: 30 users (trung bình, 4/24 ngày)
- 22h-9h: 10 users (thấp điểm, 11/24 ngày)

Dùng thời gian MÔ PHỎNG (nén 24h thành CYCLE_SECONDS) thay vì giờ thật
(datetime.now().hour) -- nếu dùng giờ thật, một lần chạy thực nghiệm dài
5-30 phút sẽ luôn rơi vào đúng 1 mức tải cố định suốt cả lần chạy, không
bao giờ thực sự test được chuyển pha cao/trung/thấp. Nén lại để 1 lần
chạy ngắn vẫn lướt qua đủ 3 mức tải, lặp lại nếu chạy dài hơn 1 chu kỳ.
"""
from locust import HttpUser, task, between, LoadTestShape
import random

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
    Traffic thay đổi theo "giờ trong ngày" MÔ PHỎNG, nén 24h thành
    CYCLE_SECONDS để 1 lần chạy thực nghiệm ngắn vẫn lướt qua đủ pha:
    - Pha cao (9h-18h thật, 37.5% chu kỳ): 80 users
    - Pha trung (18h-22h thật, 16.7% chu kỳ): 30 users
    - Pha thấp (22h-9h thật, 45.8% chu kỳ): 10 users
    Lặp lại chu kỳ nếu thực nghiệm chạy dài hơn CYCLE_SECONDS.
    """
    CYCLE_SECONDS = 6 * 60  # nén 24h mô phỏng thành 6 phút thật
    HIGH_END = CYCLE_SECONDS * 9 / 24          # hết pha cao tại 37.5%
    MED_END = HIGH_END + CYCLE_SECONDS * 4 / 24  # hết pha trung tại 54.2%
    spawn_rate = 10

    def tick(self):
        phase_time = self.get_run_time() % self.CYCLE_SECONDS
        if phase_time < self.HIGH_END:
            users = 80
        elif phase_time < self.MED_END:
            users = 30
        else:
            users = 10
        return (users, self.spawn_rate)
