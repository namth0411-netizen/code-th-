# Luồng xử lý của backend

```mermaid
sequenceDiagram
    participant UI as React
    participant API as FastAPI
    participant DB as SQLite
    participant AI as ai_engine
    UI->>API: POST /ratings
    API->>DB: Kiểm tra user, phim và lưu điểm
    DB-->>API: COMMIT
    opt Có dịch vụ TV1
        API->>AI: update_rating(user_id, movie_id, rating)
    end
    API-->>UI: JSON điểm đã lưu
    UI->>API: GET /recommendations/{user_id}
    API->>DB: Đọc lịch sử
    alt Có mô hình
        API->>AI: Yêu cầu xếp hạng
        AI-->>API: Các cặp movie_id và score
    else Chưa có mô hình
        API->>DB: Xếp theo lượt chấm và điểm trung bình
    end
    API->>DB: Lấy chi tiết phim chưa chấm
    API-->>UI: Tối đa 10 phim
```

## Giao diện đề xuất cho TV1 và TV2

Trong ai_engine, các hàm user_knn.recommend_for_user, svd_model.recommend_svd và content_based.recommend_content_based nhận user_id và top_k=10. popularity.recommend_popular chỉ nhận top_k. Mỗi hàm trả danh sách (movie_id, score) giảm dần theo mức phù hợp. Backend giả định mô hình đã sẵn sàng khi gọi hàm.

recommender_service.update_rating nhận ba số nguyên theo thứ tự trên sơ đồ. Nếu cập nhật lỗi, backend ghi log và giữ điểm đã lưu. Khi khởi động lại, TV1 cần đồng bộ điểm web để khôi phục mô hình trong bộ nhớ. Chạy một worker khi thử tích hợp. Tách tập train/test từ dữ liệu gốc, không lấy từ DB demo.
