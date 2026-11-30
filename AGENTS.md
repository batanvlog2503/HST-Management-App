# NONIMAKE BUILDING OS

- Phạm vi V1 nằm trong `docs/IMPLEMENTATION_PLAN.md`. Cập nhật `PROJECT_STATUS.md` khi hoàn tất một giai đoạn hoặc phát hiện giới hạn kiểm thử.
- Hiển thị nội dung người dùng bằng tiếng Việt. Giữ tên kỹ thuật trong mã bằng tiếng Anh.
- Frontend dùng React, TypeScript và Tailwind. Backend dùng FastAPI, SQLAlchemy và Alembic. Mỗi thay đổi lược đồ phải có migration và đường nâng cấp rõ ràng.
- Kiểm tra phân quyền tại API. Các thao tác ghi cần nhất quán với khóa ngoại, xác thực đầu vào và nhật ký.
- Kiểm thử bằng cơ sở dữ liệu tạm và dữ liệu tổng hợp. Không ghi đè, xóa hoặc chuyển dữ liệu vận hành ra ngoài theo mặc định. Không đưa `data/`, khóa, mật khẩu hoặc ảnh chụp dữ liệu thật vào gói mã nguồn.
- Kiểm tra thay đổi backend bằng pytest và thay đổi frontend bằng TypeScript, build Vite và luồng trình duyệt liên quan.
- Khi thêm phân hệ, thực thi phạm vi tòa nhà trong danh sách, chi tiết, tìm kiếm, tệp xuất và tất cả thao tác ghi. Kiểm thử quyền truy cập chéo.
- Ghi thay đổi đáng kể vào `CHANGELOG.md`. Sử dụng Git cục bộ.
- Giữ DEMO và vận hành tách biệt bằng thư mục, mã chế độ và khóa cài đặt. Khóa, bản sao lưu và dữ liệu vận hành không thuộc Git.
