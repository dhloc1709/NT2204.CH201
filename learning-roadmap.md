# Lộ trình học: Toán cấp 3 → Machine Learning

## Mục tiêu

Đọc hiểu được các khái niệm toán trong repo này: MSE, MAE, RMSE, R², gradient, learning rate, phương sai, độ lệch chuẩn.

Điểm bắt đầu: kiến thức toán cấp 3 (trung bình cộng, bình phương, căn bậc 2, đạo hàm cơ bản).

---

## Giai đoạn 1: Bắc cầu (đọc trước)

| Thứ tự | Cuốn | Tác giả | Thời gian | Dạy gì |
|--------|------|---------|-----------|--------|
| 1 | **The StatQuest Illustrated Guide to Machine Learning** | Josh Starmer | 1-2 tuần | ML bằng tranh vẽ, không công thức. MSE, R², gradient descent đều có hình |
| 2 | **Mathematics for Machine Learning** | Deisenroth, Faisal, Ong | 2-3 tháng | Ma trận, vector, đạo hàm nhiều biến, xác suất — viết cho dân CS, có code |

**StatQuest nên đọc trước.** Tác giả cũng có kênh YouTube cùng tên, xem playlist "Machine Learning" để hiểu trực quan trước khi đọc sách.

---

## Giai đoạn 2: Toán nền (đọc khi cần, không cần hết)

| Muốn hiểu... | Đọc... | Phần cần |
|-------------|--------|----------|
| Nhân ma trận, vector | **Linear Algebra** — Gilbert Strang (hoặc MIT 18.06 trên YouTube) | Chương 1-3 |
| Gradient, đạo hàm | **Calculus Made Easy** — Silvanus P. Thompson (1910) | Chương về đạo hàm |
| Xác suất, R², phương sai | **Naked Statistics** — Charles Wheelan | Toàn bộ (viết như tiểu thuyết) |

---

## Giai đoạn 3: ML thực hành (đọc song song code)

| Cuốn | Dùng để |
|------|---------|
| **Hands-On Machine Learning** — Aurélien Géron | Code Python + giải thích. Chương 2 là end-to-end ML project |
| **Deep Learning with PyTorch** — Eli Stevens | Giải thích LSTM, RNN bằng code từng dòng |

---

## Học qua video

| Kênh YouTube | Playlist | Nội dung |
|-------------|----------|----------|
| **3Blue1Green** | Essence of linear algebra | Ma trận, vector — hoạt hình hóa |
| **3Blue1Green** | Essence of calculus | Đạo hàm — hoạt hình hóa |
| **StatQuest** | Machine Learning | ML bằng tranh vẽ tay |

---

## Nếu chỉ chọn đúng 1 cuốn

**The StatQuest Illustrated Guide to Machine Learning** — Josh Starmer.

Đọc xong là hiểu: MSE, R², gradient descent, bias/variance, cross-validation, decision tree, neural network cơ bản. Rồi quay lại code repo này sẽ dễ hơn nhiều.

---

## Các khái niệm đã giải thích (tra cứu nhanh)

| Khái niệm | Dịch tiếng Việt | Câu hỏi trả lời |
|-----------|----------------|-----------------|
| **Sai số** | Đoán trật bao nhiêu | "Dự đoán sai bao nhiêu đơn vị?" |
| **MAE** | Trung bình sai số tuyệt đối | "Trung bình mỗi lần sai mấy đơn vị?" |
| **MSE** | Trung bình bình phương sai số | "Có lần nào sai xa không? (phạt nặng)" |
| **RMSE** | Căn của MSE | "Giống MAE nhưng vẫn phạt lỗi lớn" |
| **R²** | Hệ số xác định | "Model tốt hơn đoán trung bình bao nhiêu? (1=tốt, 0=vô dụng)" |
| **Gradient** | Độ dốc / hướng giảm sai số | "Vặn tham số theo hướng nào?" |
| **Learning rate** | Tốc độ học | "Mỗi lần vặn bao nhiêu?" |
| **Std** | Độ lệch chuẩn | "Dữ liệu dao động nhiều không?" |
| **Phương sai** | Bình phương độ lệch chuẩn | "Dữ liệu phân tán rộng không?" |
