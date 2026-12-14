from flask import Flask

from admin import admin_bp
from auth import auth_bp
from invoices import invoices_bp
from quotes import quotes_bp

app = Flask(__name__)
app.config["SECRET_KEY"] = "ferreteria-norte-2022"
app.config["DATABASE"] = "shop.db"

app.register_blueprint(auth_bp)
app.register_blueprint(quotes_bp)
app.register_blueprint(invoices_bp)
app.register_blueprint(admin_bp)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)
