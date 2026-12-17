---
marp: true
paginate: true
theme: default
---

# Từ một lượt chấm đến danh sách gợi ý

Đề tài 48 · Nguyễn Thanh Liêm · TV3

React gửi yêu cầu đến FastAPI. Backend đọc lịch sử từ SQLite và dùng kết quả xếp hạng của mô hình để chọn tối đa 10 phim chưa chấm.

---

# Mỗi người dùng có một điểm cho mỗi phim

**943 người dùng  ·  1.682 phim  ·  100.000 lượt chấm**

Users (1) ─── (N) Ratings (N) ─── (1) Movies

Cặp user_id và movie_id xác định một dòng duy nhất. Khi người dùng đổi từ 4 lên 5 sao, API cập nhật dòng đó và ghi thời gian mới.

---

# Thử trực tiếp trong Swagger

1. Gọi POST /users và ghi lại mã vừa nhận.
2. Gọi GET /recommendations/{user_id} và chọn phim đầu tiên.
3. Gửi POST /ratings với user_id, movie_id và rating bằng 5.
4. Mở GET /users/{id}/ratings để kiểm tra điểm.
5. Gọi lại API gợi ý. Phim vừa chấm đã ra khỏi danh sách.

Khi chưa có mô hình của nhóm, thứ tự phim dựa trên lượt chấm và điểm trung bình.
