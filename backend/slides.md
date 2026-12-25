---
marp: true
paginate: true
theme: default
---

# Kiến trúc Backend, API & Mô hình SVD

Đề tài 48 · Website gợi ý phim
**Nguyễn Thanh Liêm · TV3**

---

# Mô hình SVD (Matrix Factorization)

Phân rã ma trận đánh giá đã trừ trung bình từng người dùng $R_c$:

$$R_c \approx U_f \, \Sigma_f \, V_f^T, \qquad P = U_f \Sigma_f, \quad Q = V_f$$

Dự đoán điểm cho người dùng $u$ và phim $i$:

$$\hat{r}_{u,i} = \mu_u + p_u \cdot q_i$$

- Trừ trung bình $\mu_u$ loại bỏ thiên lệch "chấm thoáng / chấm khắt khe".
- Ô chưa đánh giá gán 0 trong $R_c$.
- Điểm dự đoán được cắt trong $[1, 5]$ khi tính RMSE.

---

# Thực nghiệm chọn số nhân tố ẩn `f` (MovieLens 100K)

Lọc phim dưới 5 rating (99.287 dòng), chia 80/20 theo user (`seed=42`), tách validation nội bộ từ tập train:

| `f` | Val P@10 | Val RMSE | Test P@10 | Test RMSE |
|---:|---:|---:|---:|---:|
| 5 | 0.0987 | 0.9887 | 0.1636 | 0.9873 |
| **10** | **0.1153** | **0.9853** | **0.1707** | **0.9826** |
| 20 | 0.0989 | 0.9916 | 0.1575 | 0.9870 |
| 30 | 0.0922 | 0.9979 | 0.1486 | 0.9911 |
| 50 | 0.0799 | 1.0059 | 0.1302 | 1.0019 |

Chốt **`f = 10`**: tốt nhất ở cả Precision@10 và RMSE; `f ≥ 20` bị overfit do ma trận thưa 93,7%.

---

# Cập nhật nhanh (Live Retrain) & So sánh CF vs SVD

**Fold-in trực giao** trong $O(|I_u| \cdot f)$ — giữ nguyên ma trận phim $Q = V_f$:

$$p_u = \sum_{j \in I_u} (r_{u,j} - \tilde{\mu}_u)\, q_j$$

- User mới chấm 1 phim dùng trung bình có damping $\tilde{\mu}_u = \frac{\sum r + \alpha \mu_{\text{global}}}{n + \alpha}$ để $p_u \neq 0$.
- **SVD vs User-based CF**:
  - SVD nén thông tin thành $f=10$ nhân tố ẩn, bắt quan hệ tiềm ẩn tốt hơn khi ma trận thưa và không cần duyệt toàn bộ láng giềng lúc gợi ý.
  - CF trực quan, dễ giải thích theo người dùng tương đồng nhưng nhạy với độ thưa.

---

# Kiến trúc Backend & Cơ sở dữ liệu

React (TV4) → FastAPI (TV3) → SQLite (`users`, `movies`, `ratings`) + `ai_engine`

**943 người dùng · 1.682 phim · 100.000 lượt chấm**

`Users (1) ─── (N) Ratings (N) ─── (1) Movies`

- Khóa chính ghép `(user_id, movie_id)` đảm bảo mỗi user có đúng một điểm/phim.
- Cột `source` (`dataset` / `web`) bảo toàn điểm web khi nạp lại MovieLens.
- Tách chế độ **website** (SQLite + Live Retrain) và **benchmark** (`train_svd()` thuần).

---

# Demo trực tiếp qua Swagger UI

1. `POST /users` → nhận mã user mới (ví dụ `944`).
2. `GET /recommendations/944?model=svd` → cold-start dùng `popularity`.
3. `POST /ratings` `{user_id: 944, movie_id: 1, rating: 5}` → lưu DB + gọi Live Retrain fold-in.
4. `GET /recommendations/944?model=svd` → chuyển sang `model="svd"`, loại phim 1.
5. `POST /ratings` `{user_id: 944, movie_id: 50, rating: 1}` → gọi lại thấy Top 10 thay đổi ngay.
6. `GET /movies?search=Toy&genre=Animation` → kiểm tra phân trang và bộ lọc.
