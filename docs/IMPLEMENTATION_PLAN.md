# Kế hoạch và lộ trình

| Giai đoạn | Phạm vi và điều kiện nghiệm thu |
| --- | --- |
| 0. Phân tích | Môi trường, PRD, kiến trúc, thiết kế dữ liệu, hệ thống thiết kế, kế hoạch thử nghiệm và Git cục bộ |
| 1. Nền tảng V1 | Thiết lập, đăng nhập, quyền tòa nhà, danh mục và hồ sơ, dashboard và so sánh, chuyển phạm vi, sơ đồ tầng, công việc, tìm kiếm, Excel, nhật ký, sao lưu và phục hồi |
| 2. Hành chính và tài chính | Công nợ, sổ thu chi/ngân sách riêng theo tòa, tài khoản nhận tiền đã xác minh, biên lai, biểu mẫu và tạo văn bản hàng loạt có duyệt, hồ sơ, Word/PDF, hợp đồng và báo cáo quản trị |
| 3. Vận hành | Kỹ thuật, tài sản, PCCC, an ninh, vệ sinh, phản ánh và sự cố, khách, điện nước, nhân sự liên tòa, ca kíp, nhà thầu, kho và ban quản trị |
| 4. Tự động hóa | Quy trình không mã, phân công định kỳ, QR, thông báo đa nguồn, dòng thời gian, báo cáo và lịch công tác |
| 5. AI | Tra cứu và tóm tắt có nguồn và có quyền. Báo cáo đầu ngày, soạn văn bản, phát hiện bất thường và dữ liệu nội bộ |
| 6. Nâng cao | Bản sao số theo bản vẽ, KPI chuẩn hóa theo diện tích và quy mô, trung tâm rủi ro, IoT, camera có kiểm soát, cổng cư dân và đào tạo |
| 7. Triển khai thương mại | Biên nhiều đơn vị, cô lập dữ liệu, triển khai máy chủ, 2FA, quyền theo nghiệp vụ và chính sách cập nhật |

Kiểm thử V1 theo từng lớp. Kiểm thử API gồm lưu bền, trạng thái sai, mã trùng, quyền chéo, nhập trước khi ghi, bảo vệ phiên và phục hồi. Kiểm thử trình duyệt gồm thiết lập, chuyển phạm vi, thêm/sửa căn hộ, sơ đồ, tìm kiếm, Excel, phục hồi, dark mode và màn hình nhỏ. Kiểm thử di chuyển SQLite sang PostgreSQL dùng dữ liệu tổng hợp.

Dashboard V1 không hiển thị công nợ, tỷ lệ thu phí, sự cố, điểm chất lượng, thiết bị và PCCC cho đến khi nguồn được xây dựng. Các mục trong lộ trình sẽ xuất hiện trên giao diện khi có luồng dữ liệu và kiểm thử tương ứng.
