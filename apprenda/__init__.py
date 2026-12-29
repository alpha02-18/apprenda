"""ENSET Mohammedia — Plateforme de formation Python (Flask application factory)."""
from flask import Flask
from apprenda import config, database
from apprenda.web import design, home, learning, messages, routes


def create_app():
    app = Flask(
        __name__,
        static_folder=str(config.BASE_DIR / "static"),
        static_url_path="/static",
    )
    app.secret_key = config.secret_key()
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=config.cookie_secure(),
    )
    app.teardown_appcontext(database.close_conn)

    routes.register_routes(app)
    learning.register(app, design.HEAD, routes.get_user, design.FOOT)
    home.register(app)
    messages.register(app)
    return app
