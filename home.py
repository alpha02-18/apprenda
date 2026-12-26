"""Page d'accueil publique, avec le même design que l'espace apprenant."""
from pathlib import Path
from flask import g, redirect, render_template_string
import core
from design import PAGE

INFO = {"py": ("Bases", "Types, fonctions, boucles et exceptions."),
        "data": ("Intermédiaire", "Statistiques, structures de données et graphiques."),
        "cf": ("Avancé", "Dérivées, primitives et algèbre.")}

def register(app):
    @app.context_processor
    def shared():
        return {"info": INFO, "logo": Path(app.static_folder, "logo.png").exists()}

    @app.get("/")
    def home():
        if g.me:
            return redirect("/app")
        return render_template_string(PAGE, user=None, uid=None, quiz=None, error=None, done=[],
                                      modules=core.MODULES, PASS=core.PASS, MAX=core.MAX_TRIES)
