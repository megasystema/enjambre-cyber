from flask import Blueprint, jsonify

from auth import login_required
from db import get_db

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/admin")
@login_required
def dashboard():
    count = get_db().execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    return f"{count} orders"


@admin_bp.route("/admin/orders/<int:order_id>")
def order_detail(order_id):
    row = get_db().execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    return jsonify(dict(row)) if row else ("Not found", 404)
