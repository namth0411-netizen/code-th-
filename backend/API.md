# API cho TV4 · http://localhost:8000

| Yêu cầu | JSON trả về |
|---|---|
| GET /movies?page=1&page_size=20&search=&genre= | `{"page":1,"page_size":20,"total":1,"items":[{"movie_id":1,"title":"Toy Story (1995)","genres":["Animation"],"poster_url":null}]}` |
| GET /movies/1 | `{"movie_id":1,"title":"Toy Story (1995)","genres":["Animation"],"poster_url":null}` |
| POST /users với `{}` hoặc bỏ body | 201 `{"user_id":944}` |
| GET /users | `[{"user_id":944}]` |
| POST /ratings với `{"user_id":944,"movie_id":1,"rating":5}` | `{"user_id":944,"movie_id":1,"rating":5}` |
| GET /users/944/ratings | `[{"movie_id":1,"title":"Toy Story (1995)","rating":5,"rated_at":1700000000}]` |
| GET /recommendations/944?model=svd | `{"user_id":944,"model":"svd","items":[{"movie_id":408,"title":"Close Shave, A (1995)","genres":["Animation","Comedy","Thriller"],"poster_url":null,"score":4.5253}]}` |

Mỗi ví dụ độc lập. Trang bắt đầu từ 1, tối đa 100 phim/trang. `GET /movies` hỗ trợ thêm hai tham số tùy chọn `search` (lọc theo tên phim, không phân biệt hoa thường) và `genre` (lọc theo thể loại khớp chính xác, không phân biệt hoa thường); `total` luôn phản ánh tổng số phim sau khi lọc.

Chấm lại sẽ thay điểm cũ. Lịch sử mới nhất trước, thời gian Unix giây.

Gợi ý nhận `cf` (mặc định), `svd`, `content` hoặc `popularity`. Trả tên mô hình thực dùng và tối đa 10 phim chưa chấm, mỗi phim có thêm `score` dạng số. User mới chưa có rating dùng `popularity`. Tham số `model=svd` chạy trực tiếp `ai_engine/svd_model.py` (`f = 10`) và tự cập nhật nhanh (fold-in) sau mỗi `POST /ratings`. Khi thiếu module AI của TV1/TV2/TV4, backend tự rơi về xếp hạng phổ biến cục bộ để đảm bảo demo giao diện.

Lỗi có dạng `{"detail":"User not found"}`. HTTP 404 khi thiếu user/phim, 422 khi sai đầu vào, 503 khi dịch vụ chưa sẵn sàng, 500 khi lỗi nội bộ.
