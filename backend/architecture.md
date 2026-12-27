# Luồng xử lý của backend và tích hợp SVD

```mermaid
sequenceDiagram
    participant UI as React (TV4)
    participant API as FastAPI (TV3)
    participant DB as SQLite
    participant SVC as recommender_service (TV1)
    participant SVD as svd_model (TV3)
    UI->>API: POST /ratings
    API->>DB: Kiểm tra user, phim và lưu điểm (source='web')
    DB-->>API: COMMIT
    alt Có recommender_service (TV1)
        API->>SVC: update_rating(user_id, movie_id, rating)
        SVC->>SVD: update_user(user_id, movie_id, rating)
    else Chưa có recommender_service
        API->>SVD: update_user(user_id, movie_id, rating)
    end
    API-->>UI: JSON điểm đã lưu
    UI->>API: GET /recommendations/{user_id}?model=svd
    API->>DB: Đọc lịch sử đã chấm
    alt User chưa có rating
        API->>DB: Dự phòng popularity
    else Có mô hình svd_model
        API->>SVD: recommend_svd(user_id, top_k=10)
        SVD-->>API: Top (movie_id, score)
    end
    API->>DB: Lọc phim đã chấm và ghép thông tin chi tiết
    API-->>UI: Tối đa 10 phim gợi ý
```

## Giao diện tích hợp cho TV1 và TV2

- `ai_engine/svd_model.py` tuân theo khuôn chung `ai_engine/base.py` do TV1 công bố: lớp `SVDRecommender` có đủ `fit`, `score_all`, `rating_predictions`, `update_user`, `recommend` (và kế thừa `BaseRecommender` tự động khi `ai_engine/base.py` tồn tại).
- Các hàm cấp module:
  - `train_svd(train_data, n_factors=10, damping=1.0, clip_range=(1.0, 5.0)) -> SVDRecommender`: hàm thuần phục vụ benchmark, **không** đọc SQLite hay cache toàn cục.
  - `recommend_svd(user_id, top_k=10, model=None) -> list[tuple[int, float]]`: truyền `model` khi chạy benchmark; không truyền `model` khi phục vụ website (tự đọc từ SQLite `MOVIE_DB` hoặc `backend/database/db.sqlite3`).
  - `update_user(user_id, movie_id, rating, model=None)` (bí danh `update_svd_user`): cập nhật nhanh vector nhân tố ẩn của user bằng phép chiếu trực giao fold-in $p_u = \sum_{j \in I_u} (r_{u,j} - \tilde{\mu}_u) q_j$, giữ nguyên $Q = V_f$.
- `user_knn.recommend_for_user`, `content_based.recommend_content_based` nhận `(user_id, top_k=10)`; `popularity.recommend_popular` nhận `top_k`.
- Khi `recommender_service` của TV1 được ghép vào nhánh chính, backend tự ưu tiên gọi `service.update_rating(user_id, movie_id, rating)` (hoặc `service.update_user` nếu không có `update_rating`). Khi chưa có `recommender_service`, backend gọi thẳng `svd_model.update_user` để user vừa chấm điểm thấy ngay gợi ý SVD thay đổi.

## Tách biệt chế độ Website và Benchmark

- **Website (serving)**: huấn luyện từ toàn bộ bảng `ratings` trong SQLite (gồm cả `source='dataset'` và `source='web'`). Sau khi khởi động lại, mọi điểm web đã commit trong SQLite đều tự động được nạp lại vào mô hình.
- **Benchmark (`run_benchmark.py` / `python -m ai_engine.svd_model`)**: gọi `train_svd(train_data, n_factors=10)` trực tiếp trên tập train/test cố định (`seed=42`, chia 80/20 theo từng user), không bao giờ đọc trạng thái serving hay điểm nhập từ website.
- Chạy một worker uvicorn khi thử Live Retrain trong bộ nhớ.
