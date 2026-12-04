from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from app.errors import ValidationError

CODE_RE = re.compile(r"^[A-Za-z0-9_-]{1,30}$")
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[0-9+\-\s]{7,20}$")


def validate_code(value: str | None, field_label: str) -> str:
    """Kiểm tra mã định danh (tối đa 30 ký tự ASCII chữ/số/gạch nối/gạch dưới)."""
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValidationError(f"{field_label} không được để trống.")
    if not CODE_RE.match(cleaned):
        raise ValidationError(
            f"{field_label} chỉ được chứa chữ cái không dấu, chữ số, '_' hoặc '-', tối đa 30 ký tự."
        )
    return cleaned


def validate_name(value: str | None, field_label: str, max_len: int = 150) -> str:
    """Kiểm tra tên Unicode không rỗng, tối đa max_len ký tự."""
    cleaned = " ".join((value or "").split())
    if not cleaned:
        raise ValidationError(f"{field_label} không được để trống.")
    if len(cleaned) > max_len:
        raise ValidationError(f"{field_label} không được vượt quá {max_len} ký tự.")
    return cleaned


def validate_optional_email(value: str | None) -> str | None:
    """Kiểm tra email tùy chọn."""
    cleaned = (value or "").strip()
    if not cleaned:
        return None
    if len(cleaned) > 120 or not EMAIL_RE.match(cleaned):
        raise ValidationError("Địa chỉ email không đúng định dạng.")
    return cleaned


def validate_optional_phone(value: str | None) -> str | None:
    """Kiểm tra số điện thoại tùy chọn dạng chuỗi."""
    cleaned = (value or "").strip()
    if not cleaned:
        return None
    if not PHONE_RE.match(cleaned):
        raise ValidationError("Số điện thoại không hợp lệ (7-20 ký tự số, khoảng trắng, '+' hoặc '-').")
    return cleaned


def validate_optional_text(value: str | None, field_label: str, max_len: int = 150) -> str | None:
    """Kiểm tra chuỗi văn bản tùy chọn."""
    cleaned = " ".join((value or "").split())
    if not cleaned:
        return None
    if len(cleaned) > max_len:
        raise ValidationError(f"{field_label} không được vượt quá {max_len} ký tự.")
    return cleaned


def validate_iso_date(value: str | None, field_label: str) -> str:
    """Kiểm tra ngày ISO YYYY-MM-DD hợp lệ."""
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValidationError(f"{field_label} không được để trống.")
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValidationError(f"{field_label} không đúng định dạng ngày (YYYY-MM-DD).") from exc
    return parsed.isoformat()


def validate_birth_date(value: str | None, today: date | None = None) -> str:
    """Kiểm tra ngày sinh hợp lệ và không ở tương lai (A-04/05)."""
    iso = validate_iso_date(value, "Ngày sinh")
    dob = date.fromisoformat(iso)
    ref = today or date.today()
    if dob > ref:
        raise ValidationError("Ngày sinh không được ở trong tương lai.")
    if dob.year < 1900:
        raise ValidationError("Ngày sinh không hợp lệ.")
    return iso


def parse_grade_10(raw: str | None, field_label: str) -> int:
    """
    Chuyển điểm nhập (0..10, tối đa 1 chữ số thập phân) thành số nguyên phần mười 0..100.
    Từ chối chuỗi rỗng, âm, >10, hoặc >1 chữ số thập phân (ví dụ 7.25).
    """
    text = (raw or "").strip().replace(",", ".")
    if not text:
        raise ValidationError(f"{field_label} không được để trống.")
    try:
        dec = Decimal(text)
    except InvalidOperation as exc:
        raise ValidationError(f"{field_label} phải là số hợp lệ từ 0.0 đến 10.0.") from exc

    if not dec.is_finite():
        raise ValidationError(f"{field_label} không hợp lệ.")
    if dec < Decimal("0") or dec > Decimal("10"):
        raise ValidationError(f"{field_label} phải nằm trong khoảng từ 0.0 đến 10.0.")

    exponent = dec.normalize().as_tuple().exponent
    if isinstance(exponent, int) and exponent < -1:
        raise ValidationError(f"{field_label} chỉ được phép tối đa 1 chữ số thập phân.")

    scaled = dec * Decimal("10")
    if scaled != scaled.to_integral_value():
        raise ValidationError(f"{field_label} chỉ được phép tối đa 1 chữ số thập phân.")
    return int(scaled)


def format_grade_10(value: int | None) -> str:
    """Hiển thị điểm thành phần phần mười (ví dụ 80 -> '8.0')."""
    if value is None:
        return "Chưa có điểm"
    return f"{value / 10:.1f}"


def format_tk_100(value: int | None) -> str:
    """Hiển thị điểm tổng kết centi-grade (ví dụ 802 -> '8.02')."""
    if value is None:
        return "Chưa có điểm"
    dec = (Decimal(value) / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{dec:.2f}"


def xep_loai_label(code: str | None) -> str:
    """Chuyển mã xếp loại sang nhãn tiếng Việt."""
    mapping = {
        "XUAT_SAC": "Xuất sắc",
        "GIOI": "Giỏi",
        "KHA": "Khá",
        "TRUNG_BINH": "Trung bình",
        "YEU": "Yếu",
    }
    if not code:
        return "Chưa xác định"
    return mapping.get(code, code)


def xep_loai_from_gpa_100(gpa: Decimal) -> str:
    """Xếp loại dựa trên ĐTB đã làm tròn 2 chữ số (BRL-22)."""
    if gpa >= Decimal("9.00"):
        return "Xuất sắc"
    if gpa >= Decimal("8.00"):
        return "Giỏi"
    if gpa >= Decimal("7.00"):
        return "Khá"
    if gpa >= Decimal("5.00"):
        return "Trung bình"
    return "Yếu"
