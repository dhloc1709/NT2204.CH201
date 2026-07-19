# SPEAKER NOTES — NT2204.CH201
### Dự đoán và Pre-warm Container dựa trên LSTM nhằm giảm Cold Start trong Serverless FaaS

> **Cách dùng:** Phần A là kịch bản nói theo từng slide (đọc lướt khi trình bày). **Phần B là phần quan trọng nhất** — ngân hàng câu hỏi phản biện tổ chức theo THUẬT TOÁN, để thủ sẵn khi thầy hỏi kỹ "thuật toán này hoạt động ra sao, làm như thế nào". Mọi số liệu ở đây đã đối chiếu với `report.tex`, `model_comparison.csv`, `summary.csv` — **không có số bịa**.
>
> **Nguyên tắc vàng khi bị hỏi khó:** cái gì đo thật thì nói thật, cái gì là ước lượng/trích dẫn thì nói rõ nguồn, cái gì chưa làm được thì thừa nhận thẳng. Đồ án này mạnh ở chỗ *trung thực về hạn chế* — đừng tô hồng, thầy sẽ đánh giá cao sự hiểu sâu hơn là con số đẹp.

---

## PHẦN A — KỊCH BẢN NÓI THEO SLIDE

### Slide 4-5 — Vấn đề và Động lực
- Serverless/FaaS: dev chỉ viết function, nền tảng lo scale + tính tiền theo lần gọi. Điểm yếu cố hữu: **cold start** — function idle 5-15 phút bị thu hồi container, request kế tiếp phải tạo lại container + khởi tạo runtime + load thư viện → trễ vài trăm ms đến vài giây.
- 3 hướng giảm cold start: (1) keep-alive pool — giữ container ấm, tốn tài nguyên; (2) snapshot/restore — không hợp ML/GPU; (3) **prediction-based pre-warming** — dùng ML dự đoán trước, cân bằng latency/cost. **Đồ án đi hướng 3.**
- Câu hỏi nghiên cứu (chốt trên slide 5): *LSTM có dự đoán invocation chính xác hơn ARIMA/Gradient Boosting trong môi trường phi tuyến không?* → đo bằng R² thật.

### Slide 7 — Kiến trúc hệ thống thực nghiệm
- 5 thành phần: **Locust** (sinh 4 workload) → **OpenFaaS Gateway** (định tuyến request, expose metrics) → **Prometheus + Grafana** (thu thập + hiển thị) → **LSTM Predictor** (PyTorch) → **Scheduler Service** (vòng lặp: query Prometheus → feature engineering → LSTM inference → cost-aware decision → `kubectl scale`).
- Nhấn: đây là hệ thống **chạy thật trên K8s (Kind)**, không phải simulation.

### Slide 8 — Dữ liệu và Kỹ thuật đặc trưng
- Dữ liệu chính huấn luyện: **Azure Functions Trace 2019** (Microsoft, production thật, 14 ngày, 12.5 tỷ invocation) — resample về 5 phút → 4,032 windows.
- Dữ liệu local: 63 windows thật (~4h chạy) + synthetic scale nhỏ để fine-tune.
- Từ dữ liệu thô → **26 đặc trưng/timestep** (chi tiết slide 11).

### Slide 9 — Xử lý và chuẩn hóa dữ liệu đầu vào
- Sliding window **W=12** (60 phút lịch sử) → dự đoán 1 bước (5 phút tới).
- **MinMaxScaler** đưa mọi cột về [0,1] (từng cột min/max riêng). Lý do: cột invocation trên Azure dao động 2.3-5.7 **triệu**, cột `hour_norm` chỉ [0,1] — không chuẩn hóa thì cột triệu áp đảo gradient.
- Chia theo **thời gian** Train 70 / Val 15 / Test 15, **không xáo trộn** (tránh nhìn thấy tương lai).

### Slide 10 — Kiến trúc mô hình LSTM
- `Input(12,26)` → `LSTM(64)` → `Dropout(0.2)` → `LSTM(32)` → `Dropout(0.2)` → `Dense(16,ReLU)` → `Dense(1)`.
- **36,641 tham số** — đếm thật từ checkpoint. Adam lr=1e-3, weight decay 1e-5, MSE loss, Early Stopping patience 15.
- (Chi tiết cách LSTM hoạt động + đếm tham số: xem Phần B1 — đây là chỗ thầy hỏi nhiều nhất.)

### Slide 11 — Các đặc trưng đầu vào (26 features)
- 4 nhóm: **Time raw/cyclic (8)**, **Lag (12)**, **Rolling stats (5)**, **Idle state (1)**.
- Điểm dễ bị hỏi: khác nhau giữa Lag và Rolling (Phần B7). Trung thực: `rolling_avg_1w` (window=1) trùng `lag_1` — đặc trưng dư, đã ghi trong report.

### Slide 13 — Chiến lược Pre-warm dựa trên chi phí
- Từ ŷ (dự đoán) → `target_total = clamp(ŷ×1.2, 1, Wmax×n)` → chia 60/30/10% cho light/medium/heavy → clamp lần 2 ở mức từng hàm (≤Wmax=3).
- Buffer 1.2 = dự phòng burst. Wmax=3 = chặn an toàn (Phần B8 — có câu chuyện bug runaway thật).
- CLS = α·norm(p95) + (1-α)·norm(replicas), α=0.7.

### Slide 14 — Xây dựng môi trường thực nghiệm nội bộ
- Toàn bộ cục bộ trên **Kind** (K8s in Docker), không phụ thuộc cloud. Locust sinh tải, Prometheus+Grafana đo.
- Đo cold vs warm thật (fn-heavy): container-init ~467ms (2 lần: 418/516ms), **tổng trễ client thật ~1.85s** (2 lần: 1.94s/1.77s, retry-loop), warm ~7ms. (Vì sao 2 số: Phần B10.)

### Slide 15 — Thiết lập thực nghiệm và Demo
- Giao diện `scripts/ui.py`: bật workload, xem realtime predicted/target/action/CLS.
- Grafana (NodePort): p95 latency, cold-start, resource usage.

### Slide 16 — Phân tích kết quả định lượng (R² + CLS)
- **R²**: Naive -0.880, ARIMA -0.187, GBoost 0.681, **LSTM 0.760** (cao nhất).
- **CLS** (thấp = tốt): GBoost 0.119, **LSTM 0.173**, ARIMA 0.218, No-pre-warm 0.230, Keep-alive 0.577.
- Trung thực: GBoost CLS còn tốt hơn LSTM chút — vì LSTM bị chặn Wmax (Phần B9).

### Slide 17 — Phân tích kết quả (Wmax + p95)
- p95: GBoost 5.07, LSTM 5.20 (thấp) vs No-pre-warm 16.83, Keep-alive 27.39 (cao).
- LSTM giữ replicas=6 cố định cả 4 workload → bị Wmax chặn, chưa phản ứng tinh tế (hạn chế calibration, **không phải** hạn chế khả năng học — R² vẫn cao nhất).

### Slide 19 — Hạn chế và Hướng phát triển
- Hạn chế lớn nhất & trung thực nhất: (1) calibration online (domain shift Azure→local); (2) cold-start-rate đo tự động ≈0 do Kind cache image; (3) đo Periodic bị nhiễu do test 5 phút < chu kỳ idle 10 phút; (4) scaler fit trên cả tập (rò rỉ nhẹ).
- Hướng phát triển: RL thay rule-based; multi-tenant/DAG; online learning; production multi-node.

### Slide 20 — Tổng kết
- LSTM chính xác nhất (R²=0.760), tiết kiệm tài nguyên rõ (6 vs 15 replica keep-alive), CLS tốt hơn keep-alive 2.6-4.8×. Đóng góp phương pháp: **α đơn nhất** tune trade-off; so sánh 3 họ model (thống kê/tree/deep) cùng điều kiện; phát hiện & vá bug runaway thật.

---

## PHẦN B — NGÂN HÀNG CÂU HỎI PHẢN BIỆN (theo thuật toán)

### B1. LSTM — "Nó hoạt động ra sao? Vì sao chọn?"

**Q: LSTM hoạt động thế nào, khác RNN thường ở đâu?**
RNN thường bị **vanishing gradient** với chuỗi dài. LSTM thêm một **cell state** $C_t$ chạy xuyên suốt như băng chuyền, thông tin quá khứ xa được giữ mà không suy giảm. Đọc/ghi vào $C_t$ do **3 cổng** điều tiết. Ở mỗi timestep $t$, với input $x_t$ và hidden cũ $h_{t-1}$:

- **Forget gate** (quên gì): $f_t = \sigma(W_f[h_{t-1},x_t]+b_f)$
- **Input gate** (ghi thêm gì): $i_t = \sigma(W_i[h_{t-1},x_t]+b_i)$, ứng viên $\tilde C_t=\tanh(W_C[h_{t-1},x_t]+b_C)$
- **Cập nhật cell**: $C_t = f_t\odot C_{t-1} + i_t\odot \tilde C_t$
- **Output gate** (xuất gì): $o_t=\sigma(W_o[h_{t-1},x_t]+b_o)$, rồi $h_t=o_t\odot\tanh(C_t)$

$\sigma$ (sigmoid) cho ra hệ số 0-1 = "van" đóng/mở. Trực giác: đọc đoạn văn từng câu, luôn giữ 1 bản tóm tắt trong đầu, câu mới thì cập nhật chứ không quên câu cũ.

**Q: Model đọc 12 bước cùng lúc hay tuần tự?**
Tuần tự, từng bước theo đúng thứ tự thời gian. Mỗi bước kết hợp (a) 26 đặc trưng của bước đó + (b) hidden state tích lũy từ mọi bước trước. Sau 12 bước, hidden cuối đã "thấy" toàn bộ 60 phút.

**Q: Vì sao 2 tầng LSTM, tầng 2 nhận gì?**
LSTM1 (H=64) trả về chuỗi 64 số ở **mỗi** bước (`return_sequences=True`). LSTM2 (H=32) đọc lại chuỗi đó để tóm tắt sâu hơn. Vì vậy input của LSTM2 = 64 (= H của LSTM1). Dropout 0.2 giữa các tầng chống overfit.

**Q: Chứng minh 36,641 tham số ở đâu ra?** (câu thầy hay "bắt")
Một tầng LSTM có 4 cổng, mỗi cổng cần $W_{ih}$ (đọc input, $4H\times I$) + $W_{hh}$ (đọc hidden cũ, $4H\times H$) + 2 bias ($4H$). Tổng 1 tầng = $4H(I+H+2)$:
- LSTM1 ($I=26,H=64$): $4\times64\times(26+64+2)=23{,}552$
- LSTM2 ($I=64,H=32$): $4\times32\times(64+32+2)=12{,}544$
- Dense1 ($32\to16$): $32\times16+16=528$
- Dense2 ($16\to1$): $16+1=17$
- **Tổng = 36,641** ✓ (khớp checkpoint)

**Q: Vì sao chọn LSTM cho bài này mà không phải model khác?**
(1) Invocation có chu kỳ dài (giờ/ngày) — cell state hợp để nhớ phụ thuộc xa. (2) Quan hệ thời gian↔invocation phi tuyến — LSTM xử lý tốt hơn model tuyến tính. (3) Nhận đồng thời nhiều feature trong 1 window. Bằng chứng: R²=0.760 cao nhất trong 4 model.

**Q: Ở quy mô lớn LSTM có khả thi không?** (bẫy từ Shahrad)
Shahrad et al. (Azure) *chủ động không* dùng deep learning per-application vì chi phí suy luận ở quy mô hàng **triệu** app không khả thi — họ dùng histogram + ARIMA. Đồ án này chỉ 3 hàm/4 workload nên chi phí suy luận LSTM không phải vấn đề. Trả lời trung thực: LSTM hợp quy mô nhỏ/trung; hyperscale cần cơ chế nhẹ hơn.

---

### B2. ARIMA — "Hoạt động ra sao? Vì sao R² âm?"

**Q: ARIMA là gì, (5,1,0) nghĩa là gì?**
ARIMA(p,d,q) = AutoRegressive Integrated Moving Average:
- **AR(p=5)**: dự đoán từ 5 giá trị trễ gần nhất: $X_t=c+\sum_{i=1}^{5}\phi_i X_{t-i}+\varepsilon_t$
- **I(d=1)**: sai phân 1 lần ($X_t-X_{t-1}$) để chuỗi **dừng** (stationary) — bỏ xu hướng.
- **MA(q=0)**: không dùng thành phần trung bình trượt của sai số.
Cài đặt: `statsmodels ARIMA(order=(5,1,0))`, fit trên **300 điểm cuối** của train (nhanh), forecast toàn bộ test.

**Q: Vì sao ARIMA R² = -0.187 (âm)?**
ARIMA là model **tuyến tính** — giả định giá trị tương lai là tổ hợp tuyến tính của quá khứ + nhiễu dừng. Nhưng invocation serverless **phi tuyến, bùng nổ đột ngột** (bursty). Khi traffic nhảy bậc, ARIMA trễ pha nặng → sai số bình phương lớn hơn cả việc đoán bằng trung bình → R² âm. Đây là **bằng chứng thực nghiệm** cho luận điểm "cần model phi tuyến như LSTM".

**Q: Sao vẫn chọn ARIMA làm baseline nếu nó tệ?**
Vì nó là **baseline thống kê kinh điển** cho time-series, và chính Shahrad dùng ARIMA làm cơ chế dự phòng ở Azure. Cho ARIMA âm chứng minh bài toán thực sự khó với phương pháp cổ điển — làm nổi bật giá trị của LSTM.

---

### B3. Gradient Boosting — "Hoạt động ra sao? Vì sao gần LSTM?"

**Q: Gradient Boosting hoạt động thế nào?**
Là **ensemble cộng dồn** nhiều cây quyết định nông, mỗi cây mới **sửa lỗi (residual)** của tổ hợp cây trước:
$$F_m(x)=F_{m-1}(x)+\nu\cdot h_m(x)$$
với $h_m$ là cây fit theo **gradient âm của loss** (với MSE, chính là residual $y-F_{m-1}(x)$), $\nu$=learning rate. Cấu hình: **80 cây, max_depth=4, lr=0.1**. Không dùng chuỗi thô mà dùng **6 đặc trưng phẳng** từ window 12: `[giá trị cuối, mean, std, min, max, (cuối−đầu)]`.

**Q: Vì sao GBoost R²=0.681, gần LSTM (0.760)?**
Cây quyết định **phi tuyến** nên bắt được quan hệ phức tạp tốt hơn ARIMA nhiều. Nhưng nó mất thông tin **thứ tự thời gian** (chỉ nhận thống kê tóm tắt của window, không "đi qua từng bước") → thua LSTM ~11.5% R². Đây là so sánh công bằng: cùng dữ liệu, cùng tập test.

**Q: Sao không dùng XGBoost?** (chi tiết trung thực)
Ban đầu định dùng XGBoost nhưng lỗi tương thích **libomp trên macOS**, nên thay bằng `sklearn.GradientBoostingRegressor` (đã ghi trong Hạn chế). Cùng họ tree-boosting, kết luận không đổi.

---

### B4. Naive — "Vì sao âm nặng nhất (-0.880)?"

**Q: Naive baseline là gì?**
Đơn giản nhất: **lấy giá trị cuối cùng của tập train, đoán y hệt cho toàn bộ test** (`np.full(len(test), train[-1])` — persistence/hằng số). Không học gì.

**Q: Vì sao R² tệ nhất?**
R² đo tương đối so với "đoán bằng trung bình". Naive đoán bằng **1 hằng số = điểm cuối train**, mà điểm đó không đại diện cho phân phối test → sai số lớn hơn cả đoán trung bình rất nhiều → R²=-0.880. Vai trò: **sàn dưới** (floor) để thấy các model khác "hơn mức không làm gì" bao nhiêu.

---

### B5. R² và các chỉ số đánh giá

**Q: Công thức R² và ý nghĩa?**
$$R^2=1-\frac{SS_{res}}{SS_{tot}}=1-\frac{\sum(y_i-\hat y_i)^2}{\sum(y_i-\bar y)^2}$$
Tử = sai số model; mẫu = sai số nếu chỉ đoán trung bình $\bar y$. R²=1 hoàn hảo; =0 ngang đoán trung bình; **<0 tệ hơn đoán trung bình**.

**Q: Ví dụ R² dương?** (thủ sẵn số)
y_thật=[10,12,8,15,10], ŷ=[9,13,9,14,11]. $SS_{res}=1+1+1+1+1=5$. $\bar y=11$, $SS_{tot}=1+1+9+16+1=28$. $R^2=1-5/28=0.821$ → giải thích 82% biến thiên.

**Q: Ví dụ R² âm?** (thủ sẵn số)
Cùng y_thật, dùng Naive "lấy giá trị trước": ŷ=[11,10,12,8,15]. $SS_{res}=1+4+16+49+25=95>28$. $R^2=1-95/28=-2.39$ → tệ hơn đoán trung bình vì trễ pha khi dữ liệu dao động mạnh.

**Q: MSE/RMSE/MAE khác nhau?**
MSE=trung bình bình phương sai số (phạt nặng sai lớn); RMSE=√MSE (cùng đơn vị với y); MAE=trung bình trị tuyệt đối sai số (ít nhạy outlier). LSTM thắng cả 4 chỉ số → kết luận vững, không phụ thuộc 1 metric.

---

### B6. CLS — "Có tới 2 công thức CLS, giải thích?"

**Q: CLS tính sao?** (LƯU Ý: đồ án có 2 CLS — phải phân biệt kẻo mâu thuẫn)
- **CLS offline** (dùng ở bảng kết quả slide 16): so sánh tổng kết sau thực nghiệm:
$$CLS=\alpha\cdot\frac{p95}{p95_{max}}+(1-\alpha)\cdot\frac{\overline{replicas}}{\overline{replicas}_{max}},\quad \alpha=0.7$$
Chuẩn hóa min-max trong chính tập 5 strategy. `replicas` = **proxy chi phí** (đồ án không có cost theo $ thật). **Thấp = tốt.**
- **CLS online** (trong vòng lặp scheduler, để log realtime): $cls=\alpha\cdot\frac{1}{1+warm\_ratio}+(1-\alpha)\cdot\frac{current}{target}$, tính mỗi tick theo tỉ lệ current/predicted.
→ Cùng tinh thần (cân bằng latency-cost) nhưng **khác công thức, khác mục đích**. Nói rõ để không bị bắt lỗi "hai chỗ số khác nhau".

**Q: α=0.7 chọn sao?**
α∈[0,1] điều tiết ưu tiên: 0.9 thiên latency (production), 0.3 thiên cost (dev/test). 0.7 = mặc định hơi nghiêng latency. **Đóng góp phương pháp**: 1 tham số đơn nhất, tune liên tục, dễ diễn giải — các bài liên quan (ACPM/Kshirsagar/Shahrad) không có.

---

### B7. Feature engineering (26 đặc trưng)

**Q: Lag khác Rolling stats chỗ nào?** (hay bị hỏi)
Lag = **chép đúng 1 giá trị** tại 1 bước (`lag_1`=đúng 5 phút trước, `lag_12`=đúng 60 phút trước), không tính toán. Rolling = lấy **cửa sổ K bước** rồi tóm tắt thành 1 số. VD K=3 trên [10,15,12]: mean=12.3, std=2.5, min=10, max=15. Đồ án dùng K=12 cho avg/std/min/max → cho model biết **xu hướng cả giờ qua**. `std_12w` cao = traffic biến động (gần Bursty), thấp = ổn định.

**Q: Có đặc trưng dư không?** (trung thực)
Có — `rolling_avg_1w` (window=1) = chính giá trị hiện tại = trùng `lag_1`. Kiểm chứng: min/max trong `scaler_params.json` của 2 cột trùng 100%. Không sai nhưng không thêm thông tin. Đã ghi trong report.

**Q: scale_factor là gì, vì sao cần?** (mấu chốt calibration)
LSTM train trên Azure (invocation hàng **triệu**), dự đoán thô ra ở thang đó. Traffic local chỉ hàng chục/trăm → phải nhân `scale_factor` rất nhỏ (~1e-3) để kéo về thang local trước khi quyết định scale. Đây chính là gốc của hạn chế calibration: dù đã nhân, dự đoán vẫn thường vượt Wmax → bão hòa.

**Q: Encode thời gian bằng sin/cos để làm gì?**
Giờ 23h và 0h nếu để số thô cách xa (23 vs 0) nhưng thực tế liền kề. Sin/cos ánh xạ lên vòng tròn → 23h và 0h gần nhau. Áp dụng cho cả chu kỳ 24h và 7 ngày.

---

### B8. Quyết định scale & Wmax

**Q: Giải thích clamp(ŷ×1.2, 1, 9)?**
`×1.2`=buffer 20% dự phòng burst. `max(1,·)`=luôn giữ ≥1 pod (tránh cold start toàn phần). `min(Wmax×n,·)`=Wmax=3 × 3 hàm = **trần 9** (target tổng), sau đó chia 60/30/10% và chặn lần 2 ở ≤3/hàm.

**Q: Wmax=3 chọn tùy tiện à?** (câu chuyện MẠNH — kể tự tin)
Không. Bản đầu **không có chặn trên** → khi LSTM dự đoán bất thường (lệch thang), target tăng vô hạn, tạo hàng trăm pod đồng thời, **crash control-plane** (615 pod zombie, etcd nghẽn resourceVersion — không phải thiếu CPU/RAM). Để tìm Wmax an toàn: scale tay từng mức, đo → từ 6 replica etcd bắt đầu nghẽn, 5 luôn ổn. Chốt **Wmax=3** (~60% ngưỡng, có buffer) + thêm **hard cap ≤5 độc lập** ngay tại hàm gọi K8s API. Đây là bằng chứng hiểu **vận hành hệ phân tán thật**, không chỉ lý thuyết.

**Q: Scale-down khi nào?**
Chỉ khi `current > target×1.5` (over-provision >50%) — tránh dao động (flapping) không cần thiết. Còn lại giữ nguyên (KEEP).

---

### B9. Kết quả "nghịch lý" — phải giải thích được

**Q: Sao Keep-alive p95 cao nhất (27ms) dù luôn giữ container ấm?**
(Số thật; giải thích là suy luận có cơ sở, nói rõ.) Trên **Kind cục bộ tài nguyên hạn chế**, keep-alive giữ **15 pod chạy đồng thời** vs 3-6 của các chiến lược khác → cạnh tranh CPU/RAM + overhead định tuyến gateway qua nhiều replica → đẩy p95 lên **dù không có cold start**. Khớp hạn chế "đơn tenant, chưa xét cạnh tranh tài nguyên" trong report. Trên cloud thật (capacity lớn) keep-alive nhiều khả năng vẫn thấp nhất như trực giác.

**Q: Sao GBoost CLS (0.119) tốt hơn LSTM (0.173)? LSTM đâu phải tốt nhất?**
Trung thực: đúng, ở CLS online GBoost nhỉnh hơn. Vì LSTM bị **Wmax chặn** giữ replicas=6 (cao hơn GBoost 3.4) → phần cost trong CLS bị phạt. **Nhưng** đây là hạn chế **calibration**, không phải khả năng học: R² offline LSTM vẫn cao nhất (0.760 vs 0.681). Nếu sửa scale_factor để LSTM không bão hòa, cost sẽ giảm. Đây là insight quan trọng: *độ chính xác offline tốt không tự động ⇒ hành vi online tốt khi có domain shift.*

**Q: Sao mỗi chiến lược replicas khác nhau?**
Cơ chế khác nhau: No-pre-warm scale 0 (pod do OpenFaaS tự tạo tối thiểu, ~3); Keep-alive cố định 15; ARIMA/GBoost fit trực tiếp traffic **local** nên dự đoán "vừa size" (~3.4); LSTM train thang **Azure** nên sau scale vẫn chạm trần 6. Bằng chứng LSTM bị chặn: replicas=6 **không đổi** qua cả 4 workload.

---

### B10. Hạ tầng & demo

**Q: Vì sao cold start có 2 số (467ms và 1.85s)?**
Đo 2 cách, mỗi cách 2 lần (N=2, mẫu nhỏ — nói rõ): (a) **container-init** = scale 0 → xóa pod → curl ngay: 418/516ms → ~467ms; (b) **tổng trễ client** = retry-loop 50ms đến khi 200: 1.94s/1.77s → ~1.85s. Số (b) phản ánh trải nghiệm thật (bị "no endpoints" nhiều lần trước khi OpenFaaS scale-from-zero xong). Phát hiện: trên hạ tầng tự triển khai, "no endpoints" lặp lại tốn hơn cả việc khởi tạo container.

**Q: 418 vs 516ms lệch ~100ms có quá nhiều không?**
Không bất thường: cách đo rất nhạy thời điểm, Kind là Docker-in-Docker thêm 1 lớp ảo hóa, host load biến động. Chính report ghi có lần cold dao động 10-40ms đến >500ms. N=2 quá nhỏ để nói "ổn định/bất thường" — đã disclose minh bạch.

**Q: Vì sao cold-start-rate tự động ≈0 mọi strategy?**
Kind cache image sẵn → cold start vài chục ms, khó phân biệt warm qua ngưỡng latency ở quy mô traffic nhỏ. Đây là giới hạn **phương pháp đo tự động**, không phải "cold start không còn là vấn đề" (đo trực tiếp vẫn thấy 467ms/1.85s).

**Q: Grafana lấy dữ liệu dự đoán từ đâu?** (nếu demo Grafana)
Hiện predicted chỉ trong log scheduler; để lên Grafana cần prediction-exporter đẩy `lstm_predicted/actual/target/cls` vào Prometheus. (Nếu chưa dựng kịp: demo bằng `ui.py` realtime + Grafana cho p95/resource.)

---

### B11. Câu hỏi trung thực / "bẫy"

**Q: Số nào trong đồ án là ước lượng/trích dẫn, không phải đo?**
Nói thẳng: bảng cold-start No-pre-warm/Keep-alive (65%/1200ms, 2%/180ms) là **trích Shahrad 2020**, ghi rõ nguồn. Cold-start-rate local ≈0 là ước lượng (heuristic latency-threshold). p95/replicas/CLS của 5 strategy là **đo thật** trên Kind. R² là **đo thật** trên Azure test set.

**Q: Hạn chế lớn nhất là gì?**
Calibration online (domain shift Azure→local khiến LSTM bão hòa Wmax) + thời lượng test 5 phút ngắn hơn chu kỳ workload (nhiễu Periodic). Cả hai đã ghi rõ, có hướng khắc phục cụ thể.

**Q: Đóng góp thật sự của đồ án?**
(1) Tham số α đơn nhất tune latency/cost, dùng chung online+offline; (2) so sánh 3 họ model (thống kê ARIMA / tree GBoost / deep LSTM) cùng điều kiện — không bài liên quan nào làm; (3) 4 workload pattern × 3 hàm × 5 strategy trên K8s thật; (4) phát hiện & vá bug runaway-scaling thật qua thực nghiệm trực tiếp.
