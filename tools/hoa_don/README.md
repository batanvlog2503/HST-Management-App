# Xuất hóa đơn từ bảng tổng

Công cụ dòng lệnh: đọc **một** file Excel bảng tổng (mỗi hộ một dòng, mỗi khoản phí một cột) và xuất **mỗi hộ một PDF** hóa đơn tiếng Việt có mã QR chuyển khoản.

## Cấu trúc bảng tổng

| Mã căn hộ | Chủ hộ | Phí quản lý | Gửi xe máy | Gửi ô tô | Tiền điện | Tiền nước | Internet | Rác/vệ sinh | Tổng |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A-101 | Nguyễn Văn An | 1.020.000 | 240.000 | | 609.000 | 210.000 | 220.000 | 30.000 | =SUM(...) |

- Dòng 1 là tiêu đề, mỗi hộ một dòng từ dòng 2.
- Kỳ thanh toán lấy từ tên file `bang_tong_MM-YYYY.xlsx`, hoặc truyền `--ky MM/YYYY`.
- Mọi cột sau `Mã căn hộ`/`Chủ hộ`, trừ `Tổng` và `Ghi chú`, là một khoản phí. Thêm hoặc đổi tên cột không cần sửa code.
- Ô trống hoặc 0: hộ không dùng khoản đó, hóa đơn không in dòng đó.
- Tổng tiền do script tự cộng. Nếu cột `Tổng` có giá trị khác, script in cảnh báo.
- Mã thanh toán: `HST-<căn hộ>-<MMYY>`, ví dụ `HST-A-101-1226`.

## Chạy

```bash
pip install openpyxl reportlab
python tao_bang_tong_mau.py bang_tong_12-2026.xlsx          # dữ liệu GIẢ 10 hộ, 7 khoản phí
cp thanh_toan.example.toml thanh_toan.local.toml          # điền chủ TK, số TK, ngân hàng, ảnh QR
python xuat_hoa_don.py bang_tong_12-2026.xlsx -o pdf
```

`thanh_toan.local.toml`, ảnh QR thật và thư mục `pdf/` nằm trong `.gitignore`. Không commit thông tin tài khoản thật vào Git.

## Kiểm thử

```bash
python -m pytest tools/hoa_don/tests -q
```
