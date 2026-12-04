from __future__ import annotations

from datetime import datetime, time, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def get_tz(tz_name: str = "Asia/Ho_Chi_Minh") -> tzinfo:
    """Lấy tzinfo theo tên múi giờ, fallback +07:00 cho Asia/Ho_Chi_Minh trên Windows thiếu tzdata."""
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        if tz_name == "Asia/Ho_Chi_Minh":
            return timezone(timedelta(hours=7), name="Asia/Ho_Chi_Minh")
        raise


VN_TZ = get_tz("Asia/Ho_Chi_Minh")


def utc_now() -> datetime:
    """Trả về datetime aware hiện tại theo UTC."""
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    """Chuỗi UTC ISO-8601 chuẩn hóa đến giây (YYYY-MM-DDTHH:MM:SSZ)."""
    return utc_now().strftime("%Y-%m-%dT%H:%M:%SZ")


def local_today_iso(tz_name: str = "Asia/Ho_Chi_Minh") -> str:
    """Ngày hiện tại theo múi giờ nghiệp vụ (YYYY-MM-DD)."""
    return datetime.now(get_tz(tz_name)).date().isoformat()


def parse_utc_iso(value: str) -> datetime:
    """Phân tích chuỗi ISO UTC thành datetime aware UTC."""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def local_date_end_to_utc_iso(date_str: str, tz_name: str = "Asia/Ho_Chi_Minh") -> str:
    """
    Theo giả định A-01: nếu người dùng chỉ nhập ngày hạn,
    mốc khóa là 00:00 ngày kế tiếp theo giờ địa phương, quy đổi sang UTC.
    """
    d = datetime.strptime(date_str.strip(), "%Y-%m-%d").date()
    next_day = d + timedelta(days=1)
    local_dt = datetime.combine(next_day, time(0, 0, 0), tzinfo=get_tz(tz_name))
    return local_dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def local_datetime_to_utc_iso(dt_str: str, tz_name: str = "Asia/Ho_Chi_Minh") -> str:
    """Chuyển chuỗi datetime-local (YYYY-MM-DDTHH:MM) sang UTC ISO."""
    clean = dt_str.strip()
    if len(clean) == 10:
        return local_date_end_to_utc_iso(clean, tz_name)
    dt = datetime.fromisoformat(clean)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=get_tz(tz_name))
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_utc_to_local(utc_iso: str | None, tz_name: str = "Asia/Ho_Chi_Minh") -> str:
    """Định dạng timestamp UTC sang giờ địa phương để hiển thị."""
    if not utc_iso:
        return ""
    dt = parse_utc_iso(utc_iso).astimezone(get_tz(tz_name))
    return dt.strftime("%d/%m/%Y %H:%M")


def format_date_vn(date_iso: str | None) -> str:
    """Định dạng YYYY-MM-DD sang DD/MM/YYYY."""
    if not date_iso:
        return ""
    try:
        d = datetime.strptime(date_iso[:10], "%Y-%m-%d").date()
        return d.strftime("%d/%m/%Y")
    except ValueError:
        return date_iso
