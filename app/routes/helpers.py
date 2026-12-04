from __future__ import annotations

from flask import request

from app.errors import ValidationError


def parse_optional_int(raw: str | None) -> int | None:
    text = (raw or "").strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def parse_required_int(raw: str | None, field_label: str) -> int:
    text = (raw or "").strip()
    if not text:
        raise ValidationError(f"{field_label} không được để trống.")
    try:
        return int(text)
    except ValueError as exc:
        raise ValidationError(f"{field_label} phải là số nguyên hợp lệ.") from exc


def get_page_arg() -> int:
    val = parse_optional_int(request.args.get("page"))
    return max(1, val) if val is not None else 1
