import os

from flask import Blueprint, request, send_file

from auth import login_required

invoices_bp = Blueprint("invoices", __name__)
INVOICE_DIR = os.path.join(os.path.dirname(__file__), "invoices")


@invoices_bp.route("/invoice")
@login_required
def download_invoice():
    name = request.args.get("file", "")
    return send_file(os.path.join(INVOICE_DIR, name))
