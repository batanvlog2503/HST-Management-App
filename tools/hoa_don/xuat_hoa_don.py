"""Xuất hóa đơn PDF cho từng hộ từ MỘT file Excel bảng tổng.

Bảng tổng: mỗi hộ một dòng. Dòng tiêu đề chứa cột "Mã căn hộ" và "Chủ hộ"; mọi
cột còn lại (trừ "Tổng" và "Ghi chú") được coi là một khoản phí, tính bằng VNĐ.
Ô trống hoặc 0 nghĩa là hộ không dùng khoản đó và khoản đó không được in.
Tổng tiền do script tự cộng. Kỳ thanh toán lấy theo thứ tự: --ky, ô cạnh nhãn
"Kỳ thanh toán" phía trên tiêu đề (nếu có), rồi tên file dạng ..._MM-YYYY.xlsx.

Cách chạy:
    pip install openpyxl reportlab
    python xuat_hoa_don.py bang_tong.xlsx -o pdf
    python xuat_hoa_don.py bang_tong.xlsx -o pdf --ky 12/2026 --config thanh_toan.local.toml
"""
import argparse
import datetime as dt
import os
import re
import sys
import tomllib
import unicodedata
from dataclasses import dataclass, field

import openpyxl
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

HERE = os.path.dirname(os.path.abspath(__file__))
BLUE = colors.HexColor("#0B5394")
LIGHT = colors.HexColor("#F2F5F9")
RED = colors.HexColor("#C0392B")
GREY = colors.HexColor("#666666")

FONT_CANDIDATES = [
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
]


def register_fonts():
    for regular, bold in FONT_CANDIDATES:
        if os.path.exists(regular) and os.path.exists(bold):
            pdfmetrics.registerFont(TTFont("VN", regular))
            pdfmetrics.registerFont(TTFont("VN-B", bold))
            return
    sys.exit("Không tìm thấy font Unicode hỗ trợ tiếng Việt. Thêm đường dẫn .ttf vào FONT_CANDIDATES.")


# ----------------------------------------------------------------- dữ liệu
@dataclass
class Invoice:
    apartment: str
    owner: str
    period: str
    items: list = field(default_factory=list)  # [(tên khoản, số tiền)] chỉ gồm khoản > 0

    @property
    def total(self):
        return sum(amount for _, amount in self.items)

    @property
    def payment_code(self):
        month, _, year = self.period.partition("/")
        return f"HST-{self.apartment.replace(' ', '')}-{month.zfill(2)}{year[-2:]}"


def normalize(text):
    text = unicodedata.normalize("NFD", str(text or "")).replace("đ", "d").replace("Đ", "D")
    return re.sub(r"\s+", " ", "".join(ch for ch in text if unicodedata.category(ch) != "Mn")).strip().lower()


def to_amount(value):
    """Ô Excel -> số tiền. Trống, công thức chưa tính hoặc chữ -> 0."""
    if isinstance(value, bool) or value is None:
        return 0
    if isinstance(value, (int, float)):
        return value
    text = str(value).strip()
    if not text or text.startswith("="):
        return 0
    digits = re.sub(r"[^\d-]", "", text)  # "1.020.000 đ" -> 1020000
    return int(digits) if digits not in ("", "-") else 0


def format_period(value):
    if isinstance(value, (dt.date, dt.datetime)):
        return value.strftime("%m/%Y")
    return str(value or "").strip()


def read_summary(path, period=None):
    ws = openpyxl.load_workbook(path, data_only=True).active
    header_row = None
    for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, 30)):
        names = [normalize(c.value) for c in row]
        if "ma can ho" in names:
            header_row = row[0].row
            break
        for i, name in enumerate(names):
            if name.startswith("ky thanh toan") and period is None and i + 1 < len(row):
                period = format_period(row[i + 1].value)
    if header_row is None:
        sys.exit(f"{path}: không tìm thấy dòng tiêu đề có cột 'Mã căn hộ'.")
    if not period:
        m = re.search(r"(\d{1,2})[-_.](\d{4})", os.path.basename(str(path)))
        if m:
            period = f"{int(m.group(1)):02d}/{m.group(2)}"
    if not period:
        sys.exit("Thiếu kỳ thanh toán: thêm ô 'Kỳ thanh toán' phía trên bảng đặt tên file dạng bang_tong_MM-YYYY.xlsx, hoặc chạy với --ky MM/YYYY.")

    code_col = owner_col = total_col = None
    fee_cols = []
    for cell in ws[header_row]:
        name = normalize(cell.value)
        if not name:
            continue
        if name == "ma can ho":
            code_col = cell.column
        elif name in ("chu ho", "ten chu ho"):
            owner_col = cell.column
        elif name.startswith("tong"):
            total_col = cell.column
        elif name.startswith("ghi chu"):
            continue
        else:
            fee_cols.append((cell.column, str(cell.value).strip()))
    if not fee_cols:
        sys.exit(f"{path}: không có cột khoản phí nào.")

    invoices = []
    for r in range(header_row + 1, ws.max_row + 1):
        code = ws.cell(r, code_col).value
        if code is None or not str(code).strip():
            continue
        owner = ws.cell(r, owner_col).value if owner_col else ""
        inv = Invoice(str(code).strip(), str(owner or "").strip(), period)
        for col, fee_name in fee_cols:
            amount = to_amount(ws.cell(r, col).value)
            if amount < 0:
                print(f"  ! Dòng {r} ({inv.apartment}): '{fee_name}' âm ({amount}), vẫn in để kiểm tra.")
            if amount != 0:
                inv.items.append((fee_name, amount))
        if total_col:
            file_total = ws.cell(r, total_col).value
            if isinstance(file_total, (int, float)) and abs(file_total - inv.total) > 1:
                print(f"  ! Dòng {r} ({inv.apartment}): cột Tổng ({file_total:,.0f}) khác tổng tự tính ({inv.total:,.0f}).")
        invoices.append(inv)
    return invoices


# ----------------------------------------------------------- số thành chữ
DIGITS = ["không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín"]


def _read_group(n, full):
    hundreds, tens, units = n // 100, n // 10 % 10, n % 10
    words = []
    if full or hundreds:
        words += [DIGITS[hundreds], "trăm"]
    if tens == 0:
        if units and words:
            words.append("linh")
        if units:
            words.append(DIGITS[units])
    elif tens == 1:
        words.append("mười")
        if units:
            words.append("lăm" if units == 5 else DIGITS[units])
    else:
        words += [DIGITS[tens], "mươi"]
        if units:
            words.append({1: "mốt", 4: "tư", 5: "lăm"}.get(units, DIGITS[units]))
    return words


def amount_in_words(amount):
    amount = int(round(amount))
    if amount == 0:
        return "Không đồng"
    units = ["", "nghìn", "triệu", "tỷ", "nghìn tỷ", "triệu tỷ"]
    groups = []
    n = abs(amount)
    while n:
        groups.append(n % 1000)
        n //= 1000
    words = []
    for i in range(len(groups) - 1, -1, -1):
        if groups[i] == 0:
            continue
        words += _read_group(groups[i], full=i != len(groups) - 1)
        if units[i]:
            words.append(units[i])
    text = " ".join(words) + " đồng"
    text = ("âm " if amount < 0 else "") + text
    return text[0].upper() + text[1:]


def vnd(x):
    return f"{int(round(x)):,}".replace(",", ".") + " đ"


# ---------------------------------------------------------------- vẽ PDF
def load_config(path):
    if path is None:
        local = os.path.join(HERE, "thanh_toan.local.toml")
        path = local if os.path.exists(local) else os.path.join(HERE, "thanh_toan.example.toml")
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    qr = cfg.get("anh_qr") or ""
    cfg["anh_qr"] = os.path.join(os.path.dirname(os.path.abspath(path)), qr) if qr else ""
    if cfg["anh_qr"] and not os.path.exists(cfg["anh_qr"]):
        print(f"  ! Không thấy ảnh QR {cfg['anh_qr']}, dùng ô QR mẫu.")
        cfg["anh_qr"] = ""
    print(f"Cấu hình: {path}")
    return cfg


def draw_qr(c, cfg, x, y, w, h):
    if cfg["anh_qr"]:
        c.drawImage(cfg["anh_qr"], x, y, w, h, preserveAspectRatio=True, anchor="c", mask="auto")
        return
    c.saveState()
    c.setStrokeColor(RED); c.setDash(3, 3); c.rect(x, y, w, h, fill=0, stroke=1)
    c.setFillColor(RED); c.setFont("VN-B", 10)
    c.drawCentredString(x + w / 2, y + h / 2, "QR MẪU – THAY SAU")
    c.restoreState()


def draw_invoice(inv, cfg, out_path):
    W, H = A4
    L, R = 18 * mm, W - 18 * mm
    c = canvas.Canvas(out_path, pagesize=A4)
    c.setTitle(f"Hóa đơn {inv.apartment} - {inv.period}")

    # Đầu trang
    c.setFillColor(BLUE); c.rect(0, H - 34 * mm, W, 34 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("VN-B", 22); c.drawString(L, H - 16 * mm, cfg.get("ten_du_an", ""))
    c.setFont("VN", 9.5)
    c.drawString(L, H - 22.5 * mm, cfg.get("ban_quan_ly", ""))
    c.drawString(L, H - 27.5 * mm, f"{cfg.get('dia_chi', '')} · Hotline: {cfg.get('hotline', '')}")
    c.setFont("VN-B", 15); c.drawRightString(R, H - 16 * mm, "HÓA ĐƠN THANH TOÁN")
    c.setFont("VN", 10); c.drawRightString(R, H - 22.5 * mm, f"Kỳ thanh toán: {inv.period}")

    # Thông tin hộ
    y = H - 48 * mm
    for label, value, color in [("Căn hộ", inv.apartment, colors.black), ("Chủ hộ", inv.owner, colors.black),
                                ("Mã thanh toán", inv.payment_code, RED)]:
        c.setFillColor(colors.black); c.setFont("VN", 10.5); c.drawString(L, y, label + ":")
        c.setFillColor(color); c.setFont("VN-B", 10.5); c.drawString(L + 32 * mm, y, value)
        y -= 6.5 * mm

    # Bảng khoản phí (chỉ khoản > 0)
    y -= 4 * mm
    c.setFillColor(BLUE); c.rect(L, y - 2.5 * mm, R - L, 8 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white); c.setFont("VN-B", 10)
    c.drawString(L + 2 * mm, y, "STT"); c.drawString(L + 16 * mm, y, "Khoản phí"); c.drawRightString(R - 2 * mm, y, "Thành tiền")
    c.setFont("VN", 10.5)
    for i, (name, amount) in enumerate(inv.items, 1):
        y -= 8 * mm
        if i % 2 == 0:
            c.setFillColor(LIGHT); c.rect(L, y - 2.5 * mm, R - L, 8 * mm, fill=1, stroke=0)
        c.setFillColor(colors.black)
        c.drawString(L + 4 * mm, y, str(i)); c.drawString(L + 16 * mm, y, name); c.drawRightString(R - 2 * mm, y, vnd(amount))
    if not inv.items:
        y -= 8 * mm; c.setFillColor(GREY); c.drawString(L + 16 * mm, y, "Không có khoản phí trong kỳ.")
    y -= 6 * mm; c.setStrokeColor(BLUE); c.setLineWidth(1); c.line(L, y, R, y)
    y -= 8 * mm
    c.setFillColor(colors.black); c.setFont("VN-B", 13); c.drawString(L + 16 * mm, y, "TỔNG CỘNG")
    c.setFillColor(RED); c.drawRightString(R - 2 * mm, y, vnd(inv.total))
    y -= 6 * mm
    c.setFillColor(GREY); c.setFont("VN", 9.5); c.drawString(L + 16 * mm, y, f"Bằng chữ: {amount_in_words(inv.total)}.")

    # Khối chuyển khoản
    y -= 10 * mm
    box_h = 72 * mm
    c.setStrokeColor(BLUE); c.setFillColor(LIGHT); c.roundRect(L, y - box_h, R - L, box_h, 3 * mm, fill=1, stroke=1)
    c.setFillColor(BLUE); c.setFont("VN-B", 12); c.drawString(L + 6 * mm, y - 9 * mm, "THÔNG TIN CHUYỂN KHOẢN")
    ty = y - 19 * mm
    for label, value, highlight in [("Chủ tài khoản", cfg.get("chu_tai_khoan", ""), False),
                                    ("Số tài khoản", cfg.get("so_tai_khoan", ""), False),
                                    ("Ngân hàng", cfg.get("ngan_hang", ""), False),
                                    ("Số tiền", vnd(inv.total), True),
                                    ("Nội dung CK", inv.payment_code, True)]:
        c.setFillColor(colors.black); c.setFont("VN", 10); c.drawString(L + 6 * mm, ty, label + ":")
        c.setFillColor(RED if highlight else colors.black); c.setFont("VN-B", 10); c.drawString(L + 34 * mm, ty, value)
        ty -= 7.5 * mm
    c.setFillColor(GREY); c.setFont("VN", 8.5)
    c.drawString(L + 6 * mm, y - box_h + 12 * mm, "Quét mã QR, nhập đúng SỐ TIỀN và ghi ĐÚNG mã thanh toán")
    c.drawString(L + 6 * mm, y - box_h + 7.5 * mm, "ở nội dung chuyển khoản để ban quản lý đối soát.")
    qr_w, qr_h = 50 * mm, 64 * mm
    draw_qr(c, cfg, R - qr_w - 5 * mm, y - box_h + 4 * mm, qr_w, qr_h)

    c.setFont("VN", 8.5); c.setFillColor(GREY)
    c.drawCentredString(W / 2, 14 * mm, f"{cfg.get('ban_quan_ly', '')} · Cảm ơn Quý cư dân đã thanh toán đúng hạn.")
    c.showPage(); c.save()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Xuất hóa đơn PDF cho từng hộ từ file Excel bảng tổng.")
    ap.add_argument("excel", help="File .xlsx bảng tổng")
    ap.add_argument("-o", "--out", default="pdf", help="Thư mục xuất PDF (mặc định: pdf)")
    ap.add_argument("--ky", help="Kỳ thanh toán MM/YYYY, ghi đè giá trị trong file")
    ap.add_argument("--config", help="File cấu hình .toml (mặc định: thanh_toan.local.toml nếu có)")
    args = ap.parse_args(argv)

    register_fonts()
    cfg = load_config(args.config)
    invoices = read_summary(args.excel, args.ky)
    os.makedirs(args.out, exist_ok=True)
    for inv in invoices:
        out = os.path.join(args.out, f"HoaDon_{inv.apartment}_{inv.period.replace('/', '-')}.pdf")
        draw_invoice(inv, cfg, out)
        print(f"✓ {inv.apartment:<7} {len(inv.items)} khoản  {vnd(inv.total):>14}  -> {out}")
    print(f"Xong: {len(invoices)} hóa đơn, tổng {vnd(sum(i.total for i in invoices))}.")


if __name__ == "__main__":
    main()
