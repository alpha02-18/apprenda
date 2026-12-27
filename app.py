"""ENSET Mohammedia — Plateforme Python entrypoint."""
from apprenda import config, core, create_app

app = create_app()

if __name__ == "__main__":
    core.init_app_data()
    app.run(host="127.0.0.1", port=5000, debug=config.debug_mode(), threaded=False)
