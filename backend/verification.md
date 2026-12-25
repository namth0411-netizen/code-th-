# Kết quả kiểm tra TV3 và thực nghiệm chọn nhân tố ẩn SVD

Môi trường: Python 3.11.9, FastAPI TestClient, NumPy 2.4.6, SQLite tạm (copy từ `backend/database/db.sqlite3`, giữ nguyên bản gốc 943 user / 1.682 phim / 100.000 rating). Các kết quả dưới đây do TV3 kiểm tra. Chưa có báo cáo kiểm thử độc lập của TV2.

## 1. Thực nghiệm chọn số nhân tố ẩn `f` cho SVD (MovieLens 100K)

Thiết lập theo `ThongSo_Chot`: lọc phim dưới 5 rating (giữ 99.287 / 100.000 rating, loại 333 phim ít rating / 713 lượt chấm), chia 80/20 theo từng user (`seed=42`) thành train (79.438) và test (19.849). Tách tiếp tập train 80/20 theo từng user (`seed=42`) thành `train_sub` (63.557) và `val` (15.881) để chọn `f` mà không làm rò dữ liệu test. Chỉ số chính: Precision@10 (phim phù hợp có rating ≥ 4); chỉ số bổ sung: RMSE (cắt trong [1, 5]).

Lệnh tái lập: `$env:OMP_NUM_THREADS="1"; $env:OPENBLAS_NUM_THREADS="1"; .\.venv\Scripts\python -m ai_engine.svd_model`

| `f` (nhân tố ẩn) | Val Precision@10 | Val RMSE | Test Precision@10 | Test RMSE | Ghi chú |
|---:|---:|---:|---:|---:|---|
| 5 | 0.0987 | 0.9887 | 0.1636 | 0.9873 | Hơi underfit |
| **10** | **0.1153** | **0.9853** | **0.1707** | **0.9826** | **Tốt nhất trên cả val và test (đã chốt)** |
| 20 | 0.0989 | 0.9916 | 0.1575 | 0.9870 | Bắt đầu overfit |
| 30 | 0.0922 | 0.9979 | 0.1486 | 0.9911 | Overfit |
| 50 | 0.0799 | 1.0059 | 0.1302 | 1.0019 | Overfit rõ |

**Kết luận**: `DEFAULT_N_FACTORS = 10` đạt kết quả tốt nhất trên cả Precision@10 lẫn RMSE ở cả tập kiểm định và tập kiểm tra. Khi `f` tăng quá 10, mô hình học cả nhiễu do độ thưa của ma trận MovieLens 100K (~93,7% ô trống được điền 0 sau khi trừ trung bình user).

## 2. Kết quả kiểm tra API, SVD và Live Retrain

| Trường hợp | Mong đợi | Thực tế |
|---|---|---|
| Swagger và OpenAPI | 200 và 7 thao tác | 200, 6 đường dẫn với 7 thao tác |
| Database rỗng | `items=[]`, user 1 không tồn tại 404, user mới gợi ý rỗng | Đạt: `total=0`, 404, `model="popularity", items=[]` |
| Phân trang `GET /movies?page=2&page_size=20` | `total=1682`, bắt đầu ở phim 21 | Đạt: `total=1682`, `movie_id=21` |
| Lọc `GET /movies?search=Toy%20Story` | Chỉ trả phim khớp tên | Đạt: `total=1` |
| Lọc `GET /movies?genre=Animation` | Chỉ trả phim có thể loại Animation | Đạt: `total=42` |
| Kết hợp `search=toy&genre=animation` | Giao cả hai điều kiện | Đạt: `total=1` |
| `GET /movies/{id}` và mã không tồn tại | 200 / 404 | Đạt: phim 1 trả Toy Story, 999999 trả 404 |
| `POST /users` và `GET /users` | Mã 944, xuất hiện trong danh sách | Đạt: 201 `{"user_id":944}` |
| `POST /ratings` dữ liệu sai (9 trường hợp) | 422 JSON chuẩn | Đạt: thiếu field, 0, 6, 4.5, true, "5", null, thừa field đều trả 422 |
| `GET /recommendations/1?model=svd` | `model="svd"`, 10 phim chưa chấm, điểm giảm dần hữu hạn | Đạt: top 3 là Close Shave (4.5253), Titanic (4.4251), L.A. Confidential (4.4030) |
| Live Retrain user mới 944 | Cold-start → `popularity`; chấm phim 1 = 5★ → `svd` (loại phim 1, điểm phân biệt); chấm phim 50 = 1★ → Top 10 đổi rõ | Đạt: cold `popularity` → `[294, 50, 181, 172, 288]` → `[294, 748, 243, 260, 259]` |
| Cập nhật điểm cũ (upsert) | Giữ đúng 1 dòng/cặp user-phim với điểm mới nhất | Đạt: chấm lại phim 1 = 4★, lịch sử còn đúng 2 dòng `{1: 4, 50: 1}` |
| Fallback khi thiếu module TV1/TV2/TV4 | `model=cf` vẫn trả 10 phim phổ biến cục bộ | Đạt: `model="popularity"`, 10 phim |
| Cách ly benchmark | `train_svd()` chạy độc lập khi `MOVIE_DB` không tồn tại | Đạt: hỗ trợ tuples, dict-of-dicts, list-of-dicts, DataFrame dài & rộng, dữ liệu rỗng |
| Toàn vẹn file gốc `backend/database/db.sqlite3` | Không bị thay đổi sau test | Đạt: trước và sau đều `(943, 1682, 100000)` |

Cần kiểm tra bổ sung sau khi ghép nhánh TV1/TV2/TV4: bộ test độc lập `backend/tests/` của TV2, `run_benchmark.py` so sánh 4 mô hình trên cùng train/test, và `data/movie_posters.csv` thật từ TMDB.
