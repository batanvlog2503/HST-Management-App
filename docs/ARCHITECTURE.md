# Kiến trúc NONIMAKE BUILDING OS

V1 phục vụ một đơn vị quản lý nhiều tòa nhà qua một hệ thống đăng nhập, một API và một cơ sở dữ liệu. Tòa nhà thuộc các dự án hoặc khu đô thị khác nhau và có thể gán nhóm vận hành riêng. Dữ liệu không giới hạn ở tám tòa DEMO.

## Các thành phần

| Thành phần | Trách nhiệm |
| --- | --- |
| React, TypeScript, Vite và Tailwind | Giao diện tiếng Việt, tìm kiếm Ctrl/Cmd+K, bộ chuyển phạm vi, quản trị căn hộ và hồ sơ |
| FastAPI và Pydantic | Xác thực, phân quyền, kiểm tra nghiệp vụ và chạy tác vụ sao lưu cục bộ |
| SQLAlchemy và Alembic | Giao dịch, ràng buộc, truy vấn có phạm vi và nâng cấp lược đồ |
| SQLite / PostgreSQL | Lưu trạng thái, phiên và nhật ký. Mặc định SQLite có WAL, khóa ngoại, chỉ mục và timeout khóa |
| Hệ thống tệp | Lưu khóa và bản sao mã hóa. Ảnh tòa nhà được lưu cùng dữ liệu và phục vụ qua API |

React đã biên dịch được FastAPI phục vụ cùng origin. Uvicorn chạy một worker, bind loopback. Trước khi ghi, API kiểm tra Host, Origin nếu có, tiêu đề yêu cầu nội bộ, phiên và quyền. Mật khẩu băm Argon2id. Phiên dùng token ngẫu nhiên với phần băm lưu trong DB và cookie HttpOnly, SameSite=Strict. Thay đổi quyền và mật khẩu thu hồi phiên tương ứng. Yêu cầu đăng nhập sai bị giới hạn theo tài khoản và địa chỉ máy gọi.

## Quyền và phạm vi

| Quyền | Quản trị viên | Điều hành viên | Quan sát viên |
| --- | --- | --- | --- |
| Đọc, tìm kiếm, dashboard, sơ đồ và nhật ký | Toàn bộ hoặc phạm vi đang chọn | Tòa được giao | Tòa được giao |
| Thay đổi căn hộ, cư dân, phương tiện, công việc | Có | Tòa được giao | Chỉ đọc |
| Tạo và xóa tòa nhà | Có | | |
| Sửa hồ sơ tòa nhà | Có | Tòa được giao | |
| Nhập và xuất Excel | Có | Tòa được giao | |
| Quản lý tài khoản, sao lưu và phục hồi | Có | | |

Bộ chọn gửi một tập ID dưới dạng tiêu đề làm việc. API tính quyền riêng từ tài khoản và kiểm tra phạm vi trong truy vấn, khóa ngoại, tra cứu, chỉnh sửa và xuất dữ liệu. Danh mục để đổi phạm vi chỉ trả về các tòa được phép. Khi sửa bản ghi, API kiểm tra cả tòa hiện tại và tòa liên kết của dữ liệu đầu vào. Chuyển cư dân giữa các căn cùng tòa dùng cập nhật căn; chuyển liên tòa cần ghi nhận rời đi và hồ sơ mới. Phạm vi làm việc lưu theo tài khoản trên từng trình duyệt.

## Tính toàn vẹn và vận hành cục bộ

Mọi số liệu điều hành được tổng hợp từ truy vấn của phạm vi đã chọn. Bản ghi công việc quá hạn khi đến trước ngày hiện tại ở Việt Nam và còn ở trạng thái mở hoặc đang thực hiện. Các biểu đồ dùng ngày tạo và ngày hoàn thành lưu thực tế. Tệp Excel nhập theo mẫu giới hạn kích thước, chặn công thức và không ghi đè bản ghi. Xem trước dùng savepoint và rollback, xác nhận kiểm tra lại trong giao dịch trước khi ghi.

Sao lưu logic dùng Fernet để mã hóa và xác thực toàn vẹn. Bản sao có phiên bản, chế độ vận hành hoặc DEMO, định danh và các hàng theo phạm vi. Bản sao từng tòa giữ khóa định danh bất biến và chỉ khôi phục lên tòa tương ứng. Phục hồi tạo bản an toàn, thay dữ liệu trong giao dịch, ghép lịch sử theo mã sự kiện và giữ nhật ký đã có. Phục hồi toàn hệ thống thu hồi phiên cũ. Mỗi thư mục dữ liệu chạy một tiến trình để sao lưu và thay đổi nghiệp vụ nhất quán. Cấu hình nhiều worker hoặc phơi API ra mạng cần thiết kế triển khai riêng.

## Mở rộng

Khi bổ sung tài chính, kỹ thuật, PCCC, vệ sinh, nhân sự, hồ sơ, nhà thầu và các phân hệ khác, dữ liệu nghiệp vụ phải có khóa tòa hoặc quan hệ xác định phạm vi. Tài liệu dùng chung, nhà thầu và nhân sự liên tòa cần bảng liên kết và kiểm tra quyền ở mỗi tòa. Tiền phải dùng số nguyên VND hoặc kiểu decimal chính xác. Số liệu tổng hợp phải truy đến chứng từ nguồn.

Tích hợp AI tương lai đi qua adapter có hợp đồng đầu vào/đầu ra gồm người gọi, tập tòa đã cấp, nguồn và mục đích. Việc tra cứu lặp lại các chính sách API, ghi nguồn vào kết quả và xử lý trường hợp thiếu dữ liệu. Đề xuất ghi cần người có quyền xác nhận. Nhà cung cấp và phạm vi dữ liệu gửi đi chỉ có hiệu lực sau khi cấu hình rõ. V1 vận hành cục bộ và không gọi AI.
