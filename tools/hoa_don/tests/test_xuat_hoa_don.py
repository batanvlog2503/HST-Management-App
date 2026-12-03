import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tao_bang_tong_mau  # noqa: E402
import xuat_hoa_don as x  # noqa: E402


def test_read_summary_skips_empty_and_zero_fees(tmp_path):
    path = tao_bang_tong_mau.build(tmp_path / "bang_tong_12-2026.xlsx")
    invoices = {i.apartment: i for i in x.read_summary(path)}
    assert len(invoices) == 10
    a305 = invoices["A-305"]  # gửi xe = 0, ô tô = 0, internet trống
    assert [name for name, _ in a305.items] == ["Phí quản lý", "Tiền điện", "Tiền nước", "Rác/vệ sinh"]
    assert a305.total == 780_000 + 322_000 + 90_000 + 30_000
    assert invoices["B-204"].payment_code == "HST-B-204-1226"
    assert invoices["B-204"].period == "12/2026"


def test_amount_in_words():
    assert x.amount_in_words(0) == "Không đồng"
    assert x.amount_in_words(105) == "Một trăm linh năm đồng"
    assert x.amount_in_words(1_020_000) == "Một triệu không trăm hai mươi nghìn đồng"
    assert x.amount_in_words(2_715_000) == "Hai triệu bảy trăm mười lăm nghìn đồng"
    assert x.amount_in_words(6_805_000) == "Sáu triệu tám trăm linh năm nghìn đồng"
    assert x.amount_in_words(21_000) == "Hai mươi mốt nghìn đồng"


def test_export_pdfs(tmp_path):
    path = tao_bang_tong_mau.build(tmp_path / "bang_tong_12-2026.xlsx")
    x.main([str(path), "-o", str(tmp_path / "pdf"), "--config",
            os.path.join(os.path.dirname(x.__file__), "thanh_toan.example.toml")])
    assert len(list((tmp_path / "pdf").glob("*.pdf"))) == 10
