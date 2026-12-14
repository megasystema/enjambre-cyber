import hashlib
import random
import string
from functools import wraps

from flask import Blueprint, redirect, request, session

from db import get_db

auth_bp = Blueprint("auth", __name__)

ADMIN_USER = "admin"
ADMIN_PASSWORD = "Norte2022!"


def hash_password(password):
    return hashlib.md5(password.encode()).hexdigest()


def new_reset_token():
    return "".join(random.choice(string.ascii_letters + string.digits) for _ in range(12))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user"):
            return redirect("/login")
        return view(*args, **kwargs)
    return wrapped


@auth_bp.route("/login", methods=["POST"])
def login():
    user = request.form.get("user", "")
    password = request.form.get("password", "")
    if user == ADMIN_USER and password == ADMIN_PASSWORD:
        session["user"] = user
        return redirect("/admin")
    row = get_db().execute("SELECT password_hash FROM staff WHERE name = ?", (user,)).fetchone()
    if row and row["password_hash"] == hash_password(password):
        session["user"] = user
        return redirect("/admin")
    return "Wrong user or password", 401


@auth_bp.route("/reset", methods=["POST"])
def reset():
    token = new_reset_token()
    get_db().execute("UPDATE staff SET reset_token = ? WHERE email = ?", (token, request.form.get("email")))
    get_db().commit()
    return "If the address exists, a reset link was sent."
