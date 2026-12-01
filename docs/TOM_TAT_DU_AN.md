# Tóm tắt dự án NONIMAKE BUILDING OS (HST Management App)

## 1. Giới thiệu
Phần mềm quản lý vận hành chung cư chạy cục bộ. Một đơn vị quản lý nhiều tòa nhà qua một hệ thống đăng nhập, một API và một cơ sở dữ liệu. Tòa nhà có thể thuộc nhiều dự án hoặc khu khác nhau. Giao diện hoàn toàn bằng tiếng Việt. Phiên bản hiện tại: 1.0.0 (30/11/2026).

## 2. Công nghệ
| Lớp | Công nghệ |
|---|---|
| Frontend | React 19, TypeScript, Vite 8, Tailwind 4, lucide-react, font Be Vietnam Pro dùng cục bộ |
| Backend | FastAPI, Uvicorn (1 worker, bind loopback), SQLAlchemy 2, Alembic |
| Cơ sở dữ liệu | SQLite (mặc định, WAL, khóa ngoại), PostgreSQL (tùy chọn, kể cả Supabase) |
| Bảo mật | Argon2id, phiên token ngẫu nhiên (cookie HttpOnly, SameSite=Strict), kiểm tra Host/Origin, giới hạn đăng nhập sai |
| Khác | openpyxl (Excel), cryptography/Fernet (sao lưu mã hóa), defusedxml, filelock |
| Kiểm thử | pytest, Playwright (Chromium) |

## 3. Chức năng V1
- Thiết lập ban đầu: tên đơn vị, tài khoản quản trị (mật khẩu từ 12 ký tự), chọn chế độ vận hành hoặc DEMO.
- Trung tâm điều hành: dashboard tổng hợp, thẻ từng tòa, bộ lọc dự án/khu/nhóm, bảng so sánh, bộ chuyển phạm vi một hoặc nhiều tòa.
- Danh mục: tòa nhà, căn hộ, cư dân, phương tiện, công việc (CRUD) và sơ đồ căn hộ theo tầng.
- Tìm kiếm bỏ dấu tiếng Việt (Ctrl/Cmd+K) theo phạm vi được cấp.
- Excel: tải mẫu, nhập có xem trước và rollback, xuất theo một hoặc nhiều tòa. Chặn công thức, giới hạn kích thước.
- Nhật ký: ghi đăng nhập, thao tác ghi, xuất và sao lưu.
- Sao lưu và phục hồi: tệp `.nmb` mã hóa, theo tòa hoặc toàn hệ thống, lịch tự động 24 giờ, bản an toàn trước khi phục hồi, xác nhận bằng mật khẩu và cụm từ.
- Giao diện: chủ đề sáng/tối, responsive, trang Hướng dẫn.

## 4. Mô hình dữ liệu
Bảng: `users`, `company`, `building_grants`, `auth_sessions`, `login_attempts`, `buildings`, `units`, `residents`, `vehicles`, `tasks`, `audit_logs`. Có một migration Alembic ban đầu.

## 5. Phân quyền
| Vai trò | Quyền |
|---|---|
| Quản trị viên | Toàn quyền: tạo/xóa tòa, quản lý tài khoản, sao lưu, phục hồi |
| Điều hành viên | Đọc/ghi, nhập/xuất Excel, sửa hồ sơ tòa được giao |
| Quan sát viên | Chỉ đọc trong tòa được giao |

Quyền được kiểm tra ở API, áp dụng phạm vi tòa cho truy vấn, tìm kiếm, chỉnh sửa và xuất dữ liệu.

## 6. Chế độ chạy
- **Vận hành:** `http://127.0.0.1:8765`, CSDL ban đầu trống, dữ liệu ở `data/production`.
- **DEMO:** `http://127.0.0.1:8766`, 8 tòa dữ liệu giả, dữ liệu ở `data/demo`, tách biệt hoàn toàn khỏi vận hành.
- **Web DEMO:** thư mục `web-demo/`, SQLite chạy trong trình duyệt.
- Trên Windows chạy bằng `START.bat` hoặc `python backend\launch.py [--demo]`.

## 7. Cài đặt nhanh
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements-dev.txt
cd frontend
npm ci
npm run build
cd ..
python backend\launch.py --demo
```
Cần PostgreSQL thì cài thêm `backend\requirements-postgres.txt`.

## 8. Cấu hình
- Không dùng file `.env`.
- `settings.local.toml` (không bắt buộc, chép từ `settings.example.toml`): cổng, thư mục dữ liệu, thư mục sao lưu, chu kỳ sao lưu.
- Biến môi trường `DATABASE_URL` (chỉ khi dùng PostgreSQL), dạng `postgresql+psycopg://user:mật-khẩu@host:5432/db`.
- Khóa `backup.key` tự sinh trong thư mục dữ liệu. Phải giữ tách khỏi bản sao lưu, mất khóa thì không giải mã được.

## 9. Dùng Supabase
1. Tạo project Supabase và đặt mật khẩu database.
2. Bấm **Connect**, chọn **Session pooler** (cổng 5432), chép chuỗi kết nối.
3. Đổi đầu chuỗi thành `postgresql+psycopg://` và mã hóa URL cho ký tự đặc biệt trong mật khẩu.
4. Đặt `$env:DATABASE_URL` rồi chạy `python backend\launch.py --demo`. Alembic tự tạo bảng.
5. Bật RLS cho mọi bảng trong schema `public` để người có anon key không đọc được dữ liệu qua REST API. Ứng dụng kết nối bằng `postgres` nên không bị ảnh hưởng.

Chỉ dùng DB trống. Không đưa chuỗi kết nối hay mật khẩu lên Git. Dữ liệu thật của cư dân cần cân nhắc trước khi đưa lên cloud.

## 10. Tiến độ và giới hạn
- Giai đoạn 0 (thiết kế) và 1 (nền tảng V1) đã hoàn tất.
- Đã kiểm thử: 12 test pytest, 1 luồng Playwright, kiểm thử PostgreSQL 17, kiểm thử bảo mật truy cập chéo tòa, quét npm và pip-audit không có lỗ hổng.
- Giới hạn: `START.bat` và việc mở trình duyệt chưa kiểm chứng trên Windows thật. Dự án nhắm Python 3.12, môi trường hiện tại dùng 3.11. MySQL chưa được hỗ trợ.

## 11. Lộ trình
2. Hành chính và tài chính: công nợ, thu chi, biên lai, Word/PDF, hợp đồng.
3. Vận hành: kỹ thuật, PCCC, an ninh, vệ sinh, sự cố, điện nước, nhân sự, kho.
4. Tự động hóa: quy trình không mã, QR, thông báo.
5. AI: tra cứu, tóm tắt, soạn văn bản, phát hiện bất thường.
6. Nâng cao: bản sao số, KPI, IoT, camera, cổng cư dân.
7. Triển khai thương mại: nhiều đơn vị, 2FA, máy chủ.

## 12. Quy ước làm việc
- Giao diện tiếng Việt, tên kỹ thuật trong mã bằng tiếng Anh.
- Mỗi thay đổi lược đồ cần migration Alembic.
- Kiểm thử bằng DB tạm và dữ liệu tổng hợp. Không đưa `data/`, khóa, mật khẩu vào Git.
- Phân hệ mới phải áp dụng phạm vi tòa ở mọi thao tác và có kiểm thử quyền chéo.
- Thay đổi đáng kể ghi vào `CHANGELOG.md`, tiến độ ghi vào `PROJECT_STATUS.md`.

## 13. Git
- `origin`: `https://github.com/batanvlog2503/HST-Management-App.git` (nhánh `main`).
- `upstream`: `https://github.com/hoangdinhvuvdl-ctrl/HST-Management-App.git` (nhánh `master`).
