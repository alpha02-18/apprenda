"""ENSET Mohammedia — Plateforme Python entrypoint."""
from apprenda import config, core, create_app

app = create_app()


def main():
    core.init_app_data()
    host, port = config.server_address()
    if config.debug_mode():
        app.run(host=host, port=port, debug=True, threaded=True)
        return
    from waitress import serve

    print(f"Apprenda est disponible sur http://{host}:{port} (Ctrl+C pour arrêter)")
    serve(app, host=host, port=port, threads=8)


if __name__ == "__main__":
    main()
