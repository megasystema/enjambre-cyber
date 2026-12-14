from flask import Blueprint, render_template_string, request

from db import get_db

quotes_bp = Blueprint("quotes", __name__)


@quotes_bp.route("/search")
def search():
    term = request.args.get("q", "")
    rows = get_db().execute(f"SELECT name, price FROM products WHERE name LIKE '%{term}%'").fetchall()
    items = "".join(f"<li>{r['name']}: {r['price']}</li>" for r in rows)
    return render_template_string("<h1>Results for " + term + "</h1><ul>" + items + "</ul>")


@quotes_bp.route("/quote", methods=["POST"])
def quote():
    name = request.form.get("name", "")
    product = request.form.get("product", "")
    get_db().execute("INSERT INTO quotes (customer, product) VALUES (?, ?)", (name, product))
    get_db().commit()
    return "Thank you, we will send your quote."
