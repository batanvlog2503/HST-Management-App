# Thiết kế cơ sở dữ liệu

| Bảng | Trường chính và quan hệ |
| --- | --- |
| `company` | Một đơn vị, tên hiển thị và dấu hiệu DEMO hoặc vận hành |
| `users` | Tên đăng nhập duy nhất, băm mật khẩu, vai trò và trạng thái |
| `building_grants` | Liên kết nhiều tài khoản với nhiều tòa nhà |
| `auth_sessions` | Băm token phiên, người dùng và thời gian hết hạn |
| `login_attempts` | Băm khóa giới hạn đăng nhập, số lần và thời điểm UTC |
| `buildings` | Mã và định danh bất biến, tên, địa chỉ, số tầng, tầng hầm, dự án, khu, nhóm, ban quản lý, chủ đầu tư và ảnh |
| `units` | Tòa, mã căn, đơn nguyên, tầng, diện tích, tình trạng sử dụng |
| `residents` | Tòa và căn hộ, mã cư dân, tên, liên hệ tùy chọn, loại cư trú và trạng thái |
| `vehicles` | Tòa và cư dân, biển số, khóa biển số chuẩn hóa, loại, màu và trạng thái |
| `tasks` | Tòa, tiêu đề, mô tả, người phụ trách, hạn, ưu tiên, trạng thái và ngày hoàn thành |
| `audit_logs` | Mã sự kiện, tài khoản, định danh tòa, loại thao tác, tài nguyên, trường đổi và thời điểm |

```mermaid
erDiagram
    COMPANY ||--o{ BUILDINGS : "một cài đặt"
    USERS ||--o{ BUILDING_GRANTS : "được cấp"
    BUILDINGS ||--o{ BUILDING_GRANTS : "quyền trên tòa"
    USERS ||--o{ AUTH_SESSIONS : "phiên"
    BUILDINGS ||--o{ UNITS : "đơn nguyên và tầng"
    UNITS ||--o{ RESIDENTS : "hồ sơ cư trú"
    RESIDENTS ||--o{ VEHICLES : "đăng ký"
    BUILDINGS ||--o{ TASKS : "công việc"
    BUILDINGS ||--o{ AUDIT_LOGS : "lịch sử thao tác"
```

Đơn vị là cấu hình của một cài đặt. Dự án, khu, nhóm, đơn nguyên và tầng là thuộc tính có thể cấu hình trong V1. Căn hộ và mã cư dân duy nhất trong từng tòa. Biển số sau khi bỏ dấu phân cách phải duy nhất trong cùng tòa. Hai khóa ngoại ghép xác nhận tòa của cư dân trùng tòa căn hộ, và tòa của xe trùng tòa cư dân. Ràng buộc xóa ngăn mất dữ liệu liên kết. Căn đang có cư dân hoạt động phải có trạng thái đang sử dụng.

Nhật ký ghi tác nhân bằng mã tài khoản, ghi tên trường chỉnh sửa và định danh bản ghi. Tòa được nhận diện bằng ID bất biến để quyền lịch sử không bị lẫn khi phục hồi. Nhật ký không lưu giá trị liên hệ, mật khẩu, biển số hoặc tên cư dân. Ngày nghiệp vụ dùng DATE. Thời điểm lưu UTC. Dữ liệu dùng múi giờ Việt Nam khi hiển thị.

SQLite được lưu tại `data/production/building-os.sqlite3` hoặc `data/demo/building-os.sqlite3`. Dùng migration Alembic khi thay đổi lược đồ. Bản sao lưu logic là đường di chuyển sang PostgreSQL. Trước khi bỏ bản nguồn, kiểm tra số liệu, khóa ngoại, quyền và quy trình khôi phục tại đích.
