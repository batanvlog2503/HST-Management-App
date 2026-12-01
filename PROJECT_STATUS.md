# Tiến độ NONIMAKE BUILDING OS

| Giai đoạn | Trạng thái | Kết quả |
| --- | --- | --- |
| 0. Kiểm tra hiện trạng | Hoàn tất | Workspace mới, Linux x86-64, Python 3.12, Node.js 24, npm 11, Chromium và Git |
| 0. Thiết kế | Hoàn tất | PRD, kiến trúc nhiều tòa, cơ sở dữ liệu, ERD, hệ thống thiết kế, lộ trình và quy tắc làm việc |
| 1. Dữ liệu và API | Hoàn tất | Alembic, SQLite, PostgreSQL, đối chiếu quyền theo tòa, tài khoản và CRUD |
| 1. Giao diện | Hoàn tất | Dashboard và so sánh, bộ chuyển phạm vi, CRUD, sơ đồ tầng, tìm kiếm, chủ đề sáng/tối, giao diện tiếng Việt |
| 1. Excel, nhật ký và sao lưu | Hoàn tất | Nhập có xem trước và rollback, xuất theo phạm vi, nhật ký, bản mã hóa, lịch sao lưu và phục hồi theo tòa/toàn hệ thống |
| 1. Kiểm thử | Hoàn tất trên Linux | 12 kiểm thử pytest, 1 luồng Playwright trên Chromium với hai kích thước màn hình và smoke test gói giải nén |
| 1. Bàn giao | Có gói Windows x64 | Gói gồm mã nguồn, tài liệu, giao diện đã biên dịch, START.bat và bộ wheel cài offline |

## Kiểm chứng

- Kiểm thử PostgreSQL 17 bao gồm phục hồi bản SQLite, giữ quyền theo tòa và cấp ID tiếp theo.
- Kiểm thử bảo mật bao gồm truy cập liên tòa qua API, tìm kiếm, bản xuất, bộ chọn và nhật ký, chặn Origin sai hoặc yêu cầu thiếu tiêu đề, giới hạn đăng nhập, kiểm tra tệp Excel và sao lưu.
- Quét npm và pip-audit không báo lỗ hổng đã biết sau khi nâng filelock lên 4.2.1. Kiểm thử Chromium ghi nhận các tài nguyên ứng dụng đều tải cục bộ.
- Bộ wheel Windows đã kiểm tra giải phụ thuộc theo đích CPython 3.12 x64. Máy hiện tại là Linux, vì vậy chuỗi lệnh START.bat và việc mở trình duyệt trên Windows còn cần kiểm tra trên máy Windows thật.
- Phân hệ tài chính, báo cáo Word/PDF, công văn, kỹ thuật và PCCC, nhân sự, IoT và AI thuộc các giai đoạn tiếp theo. Sơ đồ căn hộ V1 phản ánh danh mục theo tầng.
