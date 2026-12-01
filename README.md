# Dự án quản lý chung cư HST

Phần mềm quản lý vận hành chung cư cục bộ. V1 gồm trung tâm điều hành nhiều tòa, bộ chuyển phạm vi, tài khoản có quyền theo tòa, tòa nhà, căn hộ và sơ đồ tầng, cư dân, phương tiện, công việc, Excel, nhật ký và sao lưu mã hóa.

## Chạy trên Windows

1. Cài Python 3.12 bản Windows x64, rồi giải nén toàn bộ gói vào thư mục bạn có quyền ghi. [Python 3.12](https://www.python.org/downloads/windows/)
2. Nhấn đúp `START.bat`. Chọn **2** để thử tám tòa DEMO, hoặc **1** để mở cơ sở dữ liệu vận hành ban đầu trống.
3. Nhập tên đơn vị và tạo tài khoản quản trị với mật khẩu từ 12 ký tự. Khi dịch vụ sẵn sàng, trình khởi động mở trình duyệt. Giữ cửa sổ lệnh khi sử dụng và nhấn Ctrl+C để dừng.

Gói Windows gồm giao diện biên dịch, font cục bộ và thư viện Python dưới dạng wheel cho Python 3.12 x64. Khi đã cài Python, gói phát hành có thể cài thư viện và chạy offline. Node.js chỉ cần khi dựng lại giao diện từ mã nguồn. Dịch vụ vận hành mở tại `http://127.0.0.1:8765`. DEMO dùng `http://127.0.0.1:8766`, với cơ sở dữ liệu, phiên, khóa và thư mục riêng. Chế độ DEMO dùng tên giả, địa chỉ giả và email thuộc `example.invalid`.

Trong ứng dụng, trang **Hướng dẫn** chỉ cách thêm tòa, nhập dữ liệu và dùng các phím tắt. Giao diện responsive hoạt động trên trình duyệt di động, trong khi trình khởi động Windows chỉ phục vụ kết nối loopback của máy đang chạy.

## Excel

Mở danh mục **Căn hộ**, **Cư dân**, **Phương tiện** hoặc **Công việc**, rồi chọn **Excel**. Chọn một tòa để nhập. Tải mẫu, giữ nguyên tiêu đề và sheet **Dữ liệu**, nhập cột mã hay số điện thoại bằng định dạng Text. Làm theo sheet **Hướng dẫn**, bấm **Xem trước** và xác nhận khi toàn bộ lô hợp lệ. Cư dân tham chiếu mã căn hộ trong tòa, phương tiện tham chiếu mã cư dân trong tòa. Dòng trùng và lỗi hiển thị theo số dòng.

Khi xuất một tòa, tệp dùng định dạng mẫu của danh mục. Khi xuất nhiều tòa, tệp chứa một sheet **Tổng hợp** và một sheet cho mỗi tòa trong phạm vi. Tệp Excel có thể chứa dữ liệu liên hệ ở dạng đọc được, do đó nên lưu ở nơi phù hợp với quyền truy cập của đơn vị.

## Sao lưu, phục hồi và thiết lập

Sao chép `settings.example.toml` thành `settings.local.toml` để chọn vị trí dữ liệu, cổng, ổ sao lưu và chu kỳ. Mặc định dịch vụ tạo bản toàn hệ thống mỗi 24 giờ khi đang chạy. Bộ kiểm tra lịch quét mỗi phút. Thay đổi `backup_hours` thành `0` để tắt lịch. Bản sao được giữ cho đến khi đơn vị chủ động xử lý theo chính sách. File khóa `backup.key` ở thư mục dữ liệu và phải được bảo quản tách khỏi bản sao mã hóa. Mất khóa sẽ khiến tệp không thể giải mã.

Vào **Sao lưu & phục hồi** để tạo bản theo tòa hoặc toàn hệ thống. Khi phục hồi, kiểm tra tên và phạm vi trong hộp thoại, nhập mật khẩu hiện tại và xác nhận bằng cụm từ hiển thị. Hệ thống ghi bản an toàn trước. Bản một tòa chỉ phục hồi lên đúng tòa ban đầu. Bản toàn hệ thống phục hồi cả tài khoản và quyền từ bản sao và yêu cầu đăng nhập lại. Để giữ DEMO, dùng thư mục DEMO độc lập. Để bỏ bộ thử, dừng chế độ DEMO và chuyển thư mục DEMO sang khu vực lưu trữ theo chính sách của bạn.

### Di chuyển sang PostgreSQL

1. Tạo bản toàn hệ thống, tải tệp `.nmb` và giữ bản nguồn. Chuẩn bị cơ sở dữ liệu PostgreSQL trống và một thư mục dữ liệu mới, rồi sao chép khóa phù hợp vào đó.
2. Cài `backend/requirements-postgres.txt` trong môi trường Python. Cấu hình `DATABASE_URL` theo dạng `postgresql+psycopg://...` trong biến môi trường, thiết lập đường dẫn mới, rồi khởi động chế độ vận hành.
3. Tạo quản trị viên tạm trên DB trống, nạp bản sao, phục hồi có xác nhận, đăng nhập lại bằng tài khoản trong bản sao và đối chiếu dữ liệu từng tòa. Giữ bản nguồn đến khi nghiệm thu.

## Bản DEMO chạy trên web

Mã nguồn bản dùng thử nằm trong [web-demo](web-demo/README.md). Thư mục này giữ giao diện, dữ liệu giả lập của tám tòa nhà và SQLite chạy trong trình duyệt. Chạy `npm ci`, `npm run build` và `npx vite preview` trong `web-demo/` để mở bản thử.

## Phát triển và kiểm thử

```bash
python -m venv .venv
.venv/bin/python -m pip install -r backend/requirements-dev.txt
cd frontend
npm ci
npm run build
npx playwright install chromium
npm test
cd ../backend
../.venv/bin/python -m pytest
```

Để khởi động trên Linux sau khi build, chạy `.venv/bin/python backend/launch.py --demo` từ thư mục dự án. Đặt `CHROMIUM_PATH` nếu dùng Chromium có sẵn. Đặt `NONIMAKE_POSTGRES_TEST_URL` và cài driver PostgreSQL để chạy kiểm thử di chuyển trên cơ sở dữ liệu thử riêng.

Tài liệu gồm [Yêu cầu sản phẩm](docs/PRODUCT_REQUIREMENTS.md), [Kiến trúc](docs/ARCHITECTURE.md), [Thiết kế dữ liệu và ERD](docs/DATABASE.md), [Design System](docs/DESIGN_SYSTEM.md), [Lộ trình](docs/IMPLEMENTATION_PLAN.md), [Tiến độ](PROJECT_STATUS.md) và [Changelog](CHANGELOG.md).
