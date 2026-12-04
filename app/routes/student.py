from __future__ import annotations

from flask import Blueprint, current_app, render_template, request

from app.db import get_db
from app.repositories import catalog_repository
from app.routes.helpers import get_page_arg, parse_optional_int
from app.security import current_actor, roles_required
from app.services import course_service

student_bp = Blueprint("student", __name__)


@student_bp.route("/courses")
@roles_required("STUDENT")
def courses_list():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    hoc_ky_id = parse_optional_int(request.args.get("hoc_ky_id"))
    data = course_service.list_student_courses(
        conn,
        actor,
        hoc_ky_id=hoc_ky_id,
        page=get_page_arg(),
        per_page=current_app.config["ITEMS_PER_PAGE"],
    )
    return render_template(
        "student/courses_list.html",
        data=data,
        semesters=catalog_repository.list_hoc_ky(conn),
        filters={"hoc_ky_id": hoc_ky_id},
    )
