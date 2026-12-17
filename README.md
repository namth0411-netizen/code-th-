# Đề tài 48 · Website gợi ý phim

## Chạy backend TV3

Dùng Python 3.11, chạy từ thư mục gốc trong PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r backend/requirements.txt
.\.venv\Scripts\python -m uvicorn backend.main:app --reload
```

Mở [Swagger UI](http://127.0.0.1:8000/docs). React/Vite có thể gọi API từ localhost hoặc 127.0.0.1 cổng 5173. Trên macOS/Linux dùng python3 và .venv/bin/python.

## Nạp phim trước khi tạo người dùng

Giải nén [MovieLens 100K của GroupLens](https://files.grouplens.org/datasets/movielens/ml-100k.zip) vào data/ml-100k hoặc dùng bản TV1 giữ nguyên định dạng u.item (Latin-1) và u.data. Chạy lệnh sau trước khi tạo hồ sơ để tránh trùng mã 1–943.

```powershell
.\.venv\Scripts\python -m backend.database.load data/ml-100k
```

Nếu có data/movie_posters.csv của TV2 với hai cột movie_id,poster_url, lệnh trên tự nạp ảnh từ TMDB. Có thể chỉ định đường dẫn bằng --posters. Không đưa khóa TMDB hoặc dữ liệu MovieLens lên Git.

SQLite mặc định ở backend/database/db.sqlite3. Đặt biến MOVIE_DB cho cả lệnh nạp và máy chủ để dùng file khác. Khi chưa nạp, danh sách phim rỗng. Nạp lại giữ điểm web. File default.db và README Flask ở commit 926e993 thuộc mẫu cũ.

Khi thiếu ai_engine, backend dùng xếp hạng phổ biến cục bộ. Chế độ này cho phép thử giao diện và loại phim đã chấm, chưa thể hiện cá nhân hóa của CF, SVD hoặc Content-Based.

[JSON cho TV4](backend/API.md) · [Cơ sở dữ liệu](backend/schema.md) · [Luồng AI](backend/architecture.md) · [Báo cáo 2.5](backend/TV3-2.5.docx)
