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
)

INFO = {
    "py": ("Bases", MODULE_META["py"]["desc"]),
    "data": ("Intermédiaire", MODULE_META["data"]["desc"]),
    "cf": ("Avancé", MODULE_META["cf"]["desc"]),
}


def register(app):
    @app.context_processor
    def shared():
        return {
            "info": INFO,
            "logo": Path(app.static_folder, "logo.png").exists(),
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
