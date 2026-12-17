# Kết quả kiểm tra TV3

Python 3.11, FastAPI TestClient, SQLite tạm, MovieLens 100K gốc. Các kết quả dưới đây do TV3 tự kiểm tra. Chưa có báo cáo kiểm thử độc lập của TV2.

| Trường hợp | Mong đợi | Thực tế |
|---|---|---|
| Swagger và OpenAPI | 200 và 7 thao tác | 200, 6 đường dẫn với 7 thao tác |
| Chưa nạp dữ liệu | Danh sách rỗng | items = [] |
| User hoặc phim không tồn tại | 404 | 404 ở chi tiết, lịch sử, gợi ý và chấm phim thiếu |
| Nạp dữ liệu | 943 user, 1.682 phim, 100.000 điểm | Đúng cả ba |
| Trang 2, 20 phim/trang | Bắt đầu tại phim 21 | 21 |
| CSV poster mẫu | Chi tiết phim có URL | Có URL |
| Tạo hồ sơ | Mã tiếp theo | 944 |
| Thiếu trường, 0, 6, true, 4.5, chuỗi, null | 422 | 422 |
| Chấm lại và nạp lại | Giữ một điểm mới nhất | Một dòng, 5 sao |
| Người mới chấm phim đầu danh sách | Phim biến mất | 10 phim ban đầu, phim đã chấm bị loại |
| Giả lập 4 mô hình | Lọc trùng và phim đã chấm | Còn đúng một phim hợp lệ |
| Giả lập Live Retrain | Gọi một lần sau cập nhật | Đúng mã và điểm |

Cần chạy lại với mô hình thật, CSV thật, Swagger tương tác hoặc Postman và bộ test của TV2. Việc loại phim đã chấm chưa chứng minh mô hình đã học lại.
