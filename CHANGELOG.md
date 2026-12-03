# Nhật ký thay đổi

## Chưa phát hành

- Thêm công cụ `tools/hoa_don`: đọc một file Excel bảng tổng (mỗi hộ một dòng, mỗi khoản phí một cột) và xuất mỗi hộ một hóa đơn PDF có QR chuyển khoản. Chỉ in khoản lớn hơn 0, tự cộng tổng và ghi số tiền bằng chữ.

## 1.0.0 · 30/11/2026

- Phát hành nền tảng cục bộ với dashboard tám tòa DEMO, bộ chọn và so sánh tòa, dữ liệu SQLite và hỗ trợ PostgreSQL.
- Thêm tài khoản theo vai trò và cấp quyền tòa, danh mục, công việc, sơ đồ tầng, tìm kiếm bỏ dấu, Excel và nhật ký.
- Thêm sao lưu mã hóa toàn hệ thống hoặc theo tòa, lịch sao lưu, bản an toàn và phục hồi có xác nhận.
- Đóng gói giao diện và thư viện Python Windows x64. Cập nhật filelock 4.2.1 theo kết quả quét phụ thuộc.
