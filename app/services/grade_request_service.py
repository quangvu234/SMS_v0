from __future__ import annotations

import sqlite3
from typing import Any

from app.db import transaction
from app.errors import AuthorizationError, ConflictError, NotFoundError, ValidationError
from app.repositories import enrollment_repository, grade_repository, grade_request_repository
from app.security import Actor
from app.services import audit_service
from app.time_utils import utc_now_iso
from app.validators import parse_grade_10, validate_name, validate_optional_text


def submit_request(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    ket_qua_id: int,
    raw_cc: str | None,
    raw_gk: str | None,
    raw_ck: str | None,
    ly_do: str | None,
) -> int:
    """
    Giảng viên phụ trách gửi yêu cầu sửa/bổ sung điểm cho kết quả thuộc LHP đã khóa (FR-28, BRL-19).
    """
    if actor.role != "LECTURER" or actor.giang_vien_id is None:
        raise AuthorizationError("Chỉ Giảng viên mới được gửi yêu cầu sửa điểm.")

    kq = enrollment_repository.get_by_id(conn, ket_qua_id)
    if not kq:
        raise NotFoundError("Không tìm thấy kết quả học tập.")

    if int(kq["giang_vien_id"]) != int(actor.giang_vien_id):
        raise AuthorizationError("Bạn chỉ được gửi yêu cầu sửa điểm cho lớp học phần mình phụ trách.")

    if kq["trang_thai_diem"] != "DA_KHOA":
        raise ConflictError("Chỉ được gửi yêu cầu sửa điểm sau khi lớp học phần đã khóa điểm.")

    clean_reason = validate_name(ly_do, "Lý do sửa điểm", max_len=500)

    def parse_optional_change(raw_val: str | None, old_val: int | None, label: str) -> int | None:
        trimmed = (raw_val or "").strip()
        if trimmed == "":
            return None
        parsed = parse_grade_10(trimmed, label)
        if parsed == old_val:
            return None
        return parsed

    new_cc = parse_optional_change(raw_cc, kq["diem_cc_10"], "Điểm CC mới")
    new_gk = parse_optional_change(raw_gk, kq["diem_gk_10"], "Điểm GK mới")
    new_ck = parse_optional_change(raw_ck, kq["diem_ck_10"], "Điểm CK mới")

    if new_cc is None and new_gk is None and new_ck is None:
        raise ValidationError(
            "Vui lòng nhập ít nhất một điểm thành phần mới thực sự khác giá trị hiện tại."
        )

    now_iso = utc_now_iso()
    with transaction(conn, immediate=True):
        if grade_request_repository.get_pending_for_ket_qua(conn, ket_qua_id) is not None:
            raise ConflictError("Kết quả này đang có một yêu cầu sửa điểm chờ duyệt (BRL-19).")

        req_id = grade_request_repository.create_request(
            conn,
            ket_qua_id=ket_qua_id,
            giang_vien_id=actor.giang_vien_id,
            new_diem_cc_10=new_cc,
            new_diem_gk_10=new_gk,
            new_diem_ck_10=new_ck,
            ly_do=clean_reason,
            now_iso=now_iso,
        )
        audit_service.record_event(
            conn,
            actor,
            action="GUI_YEU_CAU_SUA_DIEM",
            target_type="YEU_CAU_SUA_DIEM",
            target_id=req_id,
            target_code=f"{kq['ma_lhp']}:{kq['ma_sv']}",
            detail=f"Giảng viên {actor.username} gửi yêu cầu sửa điểm cho {kq['ma_sv']} tại {kq['ma_lhp']}.",
        )
    return req_id


def approve_request(
    conn: sqlite3.Connection,
    actor: Actor,
    request_id: int,
    *,
    ghi_chu: str | None = None,
) -> dict[str, Any]:
    """
    Admin phê duyệt yêu cầu sửa điểm đang chờ (FR-29, BRL-20):
    - Lấy điểm mới từ bản ghi yêu cầu đã lưu (không nhận điểm từ POST duyệt)
    - Cập nhật điểm, ghi lich_su_sua_diem, đổi trạng thái DA_DUYET, ghi audit trong cùng transaction
    - Kiểm tra cảnh báo A-03 nếu điểm cũ chuyển thành đạt sau khi HV đã ghi danh học lại
    """
    if actor.role != "ADMIN" or actor.account_id is None:
        raise AuthorizationError("Chỉ Quản trị viên mới được duyệt yêu cầu sửa điểm.")

    clean_note = validate_optional_text(ghi_chu, "Ghi chú phê duyệt", max_len=300)
    now_iso = utc_now_iso()
    retake_warning = False

    with transaction(conn, immediate=True):
        req = grade_request_repository.get_by_id(conn, request_id)
        if not req:
            raise NotFoundError("Không tìm thấy yêu cầu sửa điểm.")
        if req["trang_thai"] != "CHO_DUYET":
            raise ConflictError("Yêu cầu sửa điểm này đã được xử lý trước đó, không thể duyệt lại (BRL-20).")
        if req["trang_thai_diem"] != "DA_KHOA":
            raise ConflictError("Lớp học phần của kết quả này không ở trạng thái đã khóa.")

        old_cc = req["diem_cc_10"]
        old_gk = req["diem_gk_10"]
        old_ck = req["diem_ck_10"]
        final_cc = req["new_diem_cc_10"] if req["new_diem_cc_10"] is not None else old_cc
        final_gk = req["new_diem_gk_10"] if req["new_diem_gk_10"] is not None else old_gk
        final_ck = req["new_diem_ck_10"] if req["new_diem_ck_10"] is not None else old_ck

        updated_req = grade_request_repository.resolve_request(
            conn,
            request_id,
            trang_thai="DA_DUYET",
            admin_duyet_id=actor.account_id,
            ghi_chu_duyet=clean_note,
            ngay_duyet=now_iso,
        )
        if updated_req == 0:
            raise ConflictError("Yêu cầu đã được xử lý đồng thời bởi thao tác khác.")

        kq_id = int(req["ket_qua_id"])
        grade_repository.update_scores(
            conn,
            kq_id,
            diem_cc_10=final_cc,
            diem_gk_10=final_gk,
            diem_ck_10=final_ck,
            now_iso=now_iso,
        )
        grade_repository.insert_grade_history(
            conn,
            ket_qua_id=kq_id,
            yeu_cau_id=request_id,
            actor_account_id=actor.account_id,
            actor_username_snapshot=actor.username,
            actor_kind="USER",
            old_diem_cc_10=old_cc,
            old_diem_gk_10=old_gk,
            old_diem_ck_10=old_ck,
            new_diem_cc_10=final_cc,
            new_diem_gk_10=final_gk,
            new_diem_ck_10=final_ck,
            nguon_thay_doi="DUYET_YEU_CAU",
            ghi_chu=f"Duyệt yêu cầu #{request_id} của {req['ma_gv']}. Lý do: {req['ly_do']}",
            created_at=now_iso,
        )

        # Kiểm tra giả định A-03: từ chưa đạt -> đạt trong khi đã có lần học lại
        old_tk = req["diem_tk_100"]
        new_tk = (
            final_cc + 3 * final_gk + 6 * final_ck
            if final_cc is not None and final_gk is not None and final_ck is not None
            else None
        )
        if (old_tk is None or int(old_tk) < 500) and (new_tk is not None and new_tk >= 500):
            other_retakes = grade_repository.count_other_retake_enrollments(
                conn,
                sinh_vien_id=int(req["sinh_vien_id"]),
                mon_hoc_id=int(req["mon_hoc_id"]),
                exclude_ket_qua_id=kq_id,
            )
            if other_retakes > 0:
                retake_warning = True

        warning_suffix = (
            " [CẢNH BÁO A-03: Kết quả chuyển sang Đạt sau khi học viên đã ghi danh học lại; hệ thống giữ nguyên lịch sử học lại để Admin xem xét.]"
            if retake_warning
            else ""
        )
        audit_service.record_event(
            conn,
            actor,
            action="DUYET_YEU_CAU_SUA_DIEM",
            target_type="YEU_CAU_SUA_DIEM",
            target_id=request_id,
            target_code=f"{req['ma_lhp']}:{req['ma_sv']}",
            detail=(
                f"Admin {actor.username} duyệt yêu cầu sửa điểm #{request_id} của {req['ma_gv']} "
                f"cho {req['ma_sv']} tại {req['ma_lhp']}.{warning_suffix}"
            ),
        )

    return {"request_id": request_id, "retake_warning": retake_warning}


def reject_request(
    conn: sqlite3.Connection,
    actor: Actor,
    request_id: int,
    *,
    ly_do_tu_choi: str | None,
) -> None:
    """Admin từ chối yêu cầu sửa điểm (bắt buộc nhập lý do theo A-07; giữ nguyên điểm)."""
    if actor.role != "ADMIN" or actor.account_id is None:
        raise AuthorizationError("Chỉ Quản trị viên mới được từ chối yêu cầu sửa điểm.")

    clean_reason = validate_name(ly_do_tu_choi, "Lý do từ chối", max_len=300)
    now_iso = utc_now_iso()

    with transaction(conn, immediate=True):
        req = grade_request_repository.get_by_id(conn, request_id)
        if not req:
            raise NotFoundError("Không tìm thấy yêu cầu sửa điểm.")
        if req["trang_thai"] != "CHO_DUYET":
            raise ConflictError("Yêu cầu sửa điểm này đã được xử lý trước đó (BRL-20).")

        updated = grade_request_repository.resolve_request(
            conn,
            request_id,
            trang_thai="TU_CHOI",
            admin_duyet_id=actor.account_id,
            ghi_chu_duyet=clean_reason,
            ngay_duyet=now_iso,
        )
        if updated == 0:
            raise ConflictError("Yêu cầu đã được xử lý đồng thời bởi thao tác khác.")

        audit_service.record_event(
            conn,
            actor,
            action="TU_CHOI_YEU_CAU_SUA_DIEM",
            target_type="YEU_CAU_SUA_DIEM",
            target_id=request_id,
            target_code=f"{req['ma_lhp']}:{req['ma_sv']}",
            detail=f"Admin {actor.username} từ chối yêu cầu #{request_id} cho {req['ma_sv']}. Lý do: {clean_reason}",
        )


def list_requests(
    conn: sqlite3.Connection,
    actor: Actor,
    *,
    trang_thai: str | None = None,
    search: str | None = None,
    page: int = 1,
    per_page: int = 20,
) -> dict[str, Any]:
    """Admin xem tất cả; Giảng viên chỉ xem yêu cầu của mình (FR-30)."""
    if actor.role == "ADMIN":
        scoped_gv_id = None
    elif actor.role == "LECTURER":
        if actor.giang_vien_id is None:
            raise AuthorizationError("Tài khoản giảng viên chưa liên kết hồ sơ.")
        scoped_gv_id = actor.giang_vien_id
    else:
        raise AuthorizationError("Bạn không có quyền xem danh sách yêu cầu sửa điểm.")

    page = max(1, page)
    items, total = grade_request_repository.list_requests(
        conn,
        giang_vien_id=scoped_gv_id,
        trang_thai=trang_thai or None,
        search=(search or "").strip() or None,
        limit=per_page,
        offset=(page - 1) * per_page,
    )
    total_pages = max(1, (total + per_page - 1) // per_page)
    return {"items": items, "total": total, "page": page, "total_pages": total_pages}


def get_request_submission_context(
    conn: sqlite3.Connection,
    actor: Actor,
    ket_qua_id: int,
) -> dict[str, Any]:
    """Lấy dữ liệu cho form gửi yêu cầu sửa điểm của Giảng viên phụ trách."""
    if actor.role != "LECTURER" or actor.giang_vien_id is None:
        raise AuthorizationError("Chỉ Giảng viên mới được gửi yêu cầu sửa điểm.")
    kq = enrollment_repository.get_by_id(conn, ket_qua_id)
    if not kq:
        raise NotFoundError("Không tìm thấy kết quả học tập.")
    if int(kq["giang_vien_id"]) != int(actor.giang_vien_id):
        raise AuthorizationError("Bạn chỉ được thao tác trên lớp học phần mình phụ trách.")
    if kq["trang_thai_diem"] != "DA_KHOA":
        raise ConflictError("Lớp học phần chưa khóa điểm, vui lòng nhập điểm trực tiếp.")
    pending = grade_request_repository.get_pending_for_ket_qua(conn, ket_qua_id)
    return {"kq": kq, "pending": pending}
