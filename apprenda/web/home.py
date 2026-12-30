"""Page d'accueil publique, avec le même design que l'espace apprenant."""
from pathlib import Path
from flask import g, redirect, render_template_string
from apprenda import core
from apprenda.web.design import (
    MODULE_META,
    PAGE,
    _module_icon_svg,
    build_cert_context,
    build_module_cards,
    format_num,
)
from apprenda.web.messages import unread_count

INFO = {
    "py": ("Bases", MODULE_META["py"]["desc"]),
    "data": ("Intermédiaire", MODULE_META["data"]["desc"]),
    "cf": ("Avancé", MODULE_META["cf"]["desc"]),
}


def register(app):
    app.jinja_env.filters["num"] = format_num

    @app.context_processor
    def shared():
        def asset(name):
            path = Path(app.static_folder, name)
            return f"/static/{name}?v={int(path.stat().st_mtime)}" if path.exists() else f"/static/{name}"

        has_light = Path(app.static_folder, "logo-light.png").exists()
        has_dark = Path(app.static_folder, "logo-dark.png").exists()
        has_legacy = Path(app.static_folder, "logo.png").exists()
        return {
            "info": INFO,
            "asset": asset,
            "unread_messages": unread_count(),
            "logo": has_light or has_legacy,
            "logo_light": asset("logo-light.png") if has_light else (asset("logo.png") if has_legacy else ""),
            "logo_dark": asset("logo-dark.png") if has_dark else (asset("logo-light.png") if has_light else (asset("logo.png") if has_legacy else "")),
            "module_icon": _module_icon_svg,
        }

    @app.get("/")
    def home():
        if g.me:
            return redirect("/app")
        cards = build_module_cards(user=None)
        cert_ctx = build_cert_context(user=None, uid=None)
        return render_template_string(
            PAGE,
            user=None,
            uid=None,
            quiz=None,
            error=None,
            done=[],
            skills=[],
            open_attempts=[],
            progress=0,
            modules=core.MODULES,
            module_cards=cards,
            total_modules=len(core.MODULES),
            total_questions=len(core.BANK),
            PASS=core.PASS,
            MAX=core.MAX_TRIES,
            active_nav="programme",
            **cert_ctx,
        )
