from __future__ import annotations

from flask import Blueprint, render_template

from app.db import get_db
from app.repositories import report_repository
from app.security import current_actor, login_required
from app.services import profile_service

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
@login_required
def index():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    stats = report_repository.count_overview_stats(conn) if actor.role == "ADMIN" else None
    return render_template("home.html", actor=actor, stats=stats)


@main_bp.route("/profile")
@login_required
def profile():
    actor = current_actor()
    assert actor is not None
    conn = get_db()
    data = profile_service.get_own_profile(conn, actor)
    return render_template("profile.html", data=data)


@main_bp.route("/health")
def health():
    return {"status": "ok"}, 200
