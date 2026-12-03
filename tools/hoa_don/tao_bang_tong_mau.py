"""Tạo file Excel bảng tổng GIẢ (dữ liệu tổng hợp) để thử xuất hóa đơn.

Cấu trúc: dòng 1 là tiêu đề, mỗi hộ một dòng, cột A = Mã căn hộ, cột B = Chủ hộ, 7 cột tiếp theo
là các khoản phí (VNĐ). Hộ không dùng khoản nào thì để trống hoặc 0.

Cách chạy:
    python tao_bang_tong_mau.py [đường_dẫn_xlsx]

Kỳ thanh toán lấy từ tên file (vd bang_tong_12-2026.xlsx) hoặc --ky khi xuất.
"""
import os
import sys

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

PERIOD = "12/2026"
FEE_COLUMNS = ["Phí quản lý", "Gửi xe máy", "Gửi ô tô", "Tiền điện", "Tiền nước", "Internet", "Rác/vệ sinh"]

# Tên và số liệu đều là dữ liệu GIẢ. None = để trống ô.
ROWS = [
    ("A-101", "Nguyễn Văn An",   1_020_000, 240_000, None,      609_000, 210_000, 220_000, 30_000),
    ("A-102", "Trần Thị Bích",     840_000, None,    1_500_000, 928_000, 270_000, None,    30_000),
    ("A-201", "Lê Hoàng Cường",  1_320_000, 360_000, None,      435_000, 135_000, 180_000, 30_000),
    ("A-202", "Phạm Minh Đức",     960_000, 120_000, 1_500_000, 1_160_000, 330_000, 220_000, 30_000),
    ("A-305", "Hoàng Thu Hà",      780_000, 0,       0,         322_000, 90_000,  None,    30_000),
    ("B-103", "Vũ Quốc Huy",     1_140_000, 240_000, None,      754_000, 225_000, 250_000, None),
    ("B-204", "Đặng Ngọc Lan",     900_000, None,    None,      None,    None,    None,    30_000),
    ("B-307", "Bùi Thanh Long",  1_500_000, 120_000, 3_000_000, 1_450_000, 405_000, 300_000, 30_000),
    ("B-410", "Đỗ Khánh Linh",     720_000, 120_000, None,      0,       60_000,  180_000, 30_000),
    ("C-112", "Ngô Gia Bảo",     1_080_000, None,    1_500_000, 870_000, 240_000, 220_000, 30_000),
]


def build(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "BangTong"
    headers = ["Mã căn hộ", "Chủ hộ", *FEE_COLUMNS, "Tổng"]
    ws.append(headers)
    head_row = 1
    for cell in ws[head_row]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="0B5394")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    first_fee, last_fee = get_column_letter(3), get_column_letter(2 + len(FEE_COLUMNS))
    for r, row in enumerate(ROWS, start=head_row + 1):
        ws.append([*row, f"=SUM({first_fee}{r}:{last_fee}{r})"])
        for c in range(3, len(headers) + 1):
            ws.cell(r, c).number_format = "#,##0"
    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 20
    for c in range(3, len(headers) + 1):
        ws.column_dimensions[get_column_letter(c)].width = 13
    ws.freeze_panes = ws.cell(head_row + 1, 1)
    wb.save(path)
    recalc(path)
    return path


def recalc(path):
    """Cho LibreOffice tính sẵn cột Tổng để mọi trình xem đều thấy số (bỏ qua nếu không có)."""
    import shutil, subprocess, tempfile
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return
    path = os.path.abspath(path)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([soffice, "--headless", f"-env:UserInstallation=file://{tmp}/profile",
                        "--convert-to", "xlsx", "--outdir", tmp, path],
                       check=False, capture_output=True, timeout=120)
        out = os.path.join(tmp, os.path.basename(path))
        if os.path.exists(out):
            shutil.copyfile(out, path)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else f"bang_tong_{PERIOD.replace('/', '-')}.xlsx"
    print("Đã tạo", build(out))
