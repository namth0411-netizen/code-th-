# Đề tài 48 · Website gợi ý phim

## Chạy backend TV3

Dùng Python 3.11, chạy từ thư mục gốc trong PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend/requirements.txt
.\.venv\Scripts\python -m uvicorn backend.main:app --reload
```

Mở [Swagger UI](http://127.0.0.1:8000/docs). React/Vite có thể gọi API từ localhost hoặc 127.0.0.1 cổng 5173. Trên macOS/Linux dùng `python3` và `.venv/bin/python`.

Nếu NumPy/OpenBLAS chạy chậm hoặc treo trên Windows khi tinh chỉnh SVD, đặt `$env:OPENBLAS_NUM_THREADS="1"` trước khi chạy.

## Nạp phim trước khi tạo người dùng

Giải nén [MovieLens 100K của GroupLens](https://files.grouplens.org/datasets/movielens/ml-100k.zip) vào `data/raw/ml-100k` (hoặc `data/ml-100k`), giữ nguyên định dạng `u.item` (Latin-1) và `u.data`. Chạy lệnh sau trước khi tạo hồ sơ để tránh trùng mã 1–943.

```powershell
.\.venv\Scripts\python -m backend.database.load data/raw/ml-100k
```

Nếu có `data/movie_posters.csv` của TV2 với các cột `movie_id,poster_url`, lệnh trên tự nạp ảnh từ TMDB. Có thể chỉ định đường dẫn bằng `--posters`. Không đưa khóa TMDB hoặc dữ liệu MovieLens lên Git.

SQLite mặc định ở `backend/database/db.sqlite3`. Đặt biến `MOVIE_DB` cho cả lệnh nạp và máy chủ để dùng file khác. Khi chưa nạp, danh sách phim rỗng. Nạp lại giữ điểm web. File `default.db` ở commit `926e993` thuộc mẫu cũ.

## Mô hình SVD (TV3) và Live Retrain

Module [ai_engine/svd_model.py](ai_engine/svd_model.py) cài đặt Matrix Factorization bằng Truncated SVD trên ma trận đã trừ trung bình từng user, khóa `DEFAULT_N_FACTORS = 10` dựa trên kiểm định MovieLens 100K (lọc phim dưới 5 rating, chia 80/20 theo từng user, `seed=42`).

Chạy lại thực nghiệm chọn số nhân tố ẩn `f ∈ {5, 10, 20, 30, 50}`:

```powershell
$env:OMP_NUM_THREADS="1"; $env:OPENBLAS_NUM_THREADS="1"
.\.venv\Scripts\python -m ai_engine.svd_model
```

Có thể truyền `--data-dir data/raw/ml-100k` để đọc trực tiếp từ `u.data` thay vì SQLite.

Khi gọi `GET /recommendations/{user_id}?model=svd`, backend chạy trực tiếp `ai_engine.svd_model.recommend_svd`. Khi người dùng chấm điểm qua `POST /ratings`, backend ưu tiên gọi `ai_engine.recommender_service.update_rating` của TV1 (nếu có); khi chưa có service của TV1, backend gọi trực tiếp `ai_engine.svd_model.update_user` để cập nhật nhanh vector nhân tố ẩn của user (fold-in) trong bộ nhớ. Với `cf` hoặc `content` khi thiếu module tương ứng của TV1/TV4, backend dùng xếp hạng phổ biến cục bộ để demo giao diện.

[JSON cho TV4](backend/API.md) · [Cơ sở dữ liệu](backend/schema.md) · [Luồng AI](backend/architecture.md) · [Kiểm tra & Thực nghiệm SVD](backend/verification.md) · [Slide Marp](backend/slides.md) · [Báo cáo 2.5 & SVD](backend/TV3-2.5.docx)
