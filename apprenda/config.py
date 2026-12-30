"""Configuration loader reading environment variables and local `.env` file."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = BASE_DIR / ".env"

# Load `.env` once without overriding explicit process environment variables.
load_dotenv(ENV_PATH, override=False)

DEFAULT_DB_PATH = BASE_DIR / "data.json"
DEFAULT_OUTBOX_PATH = BASE_DIR / "outbox"
SECRET_KEY_PATH = BASE_DIR / "secret.key"


def secret_key():
    env_secret = (os.getenv("SECRET_KEY") or "").strip()
    if env_secret:
        return env_secret
    if not SECRET_KEY_PATH.exists():
        import secrets
        SECRET_KEY_PATH.write_text(secrets.token_hex(32), "utf-8")
    return SECRET_KEY_PATH.read_text("utf-8").strip()


def cookie_secure():
    return (os.getenv("COOKIE_SECURE") or "0").strip().lower() in ("1", "true", "yes")


def app_url():
    url = (os.getenv("APP_URL") or "").strip().rstrip("/")
    return url if url.startswith(("http://", "https://")) else ""


def trust_proxy():
    return (os.getenv("TRUST_PROXY") or "0").strip().lower() in ("1", "true", "yes")


def server_address():
    host = (os.getenv("HOST") or "127.0.0.1").strip()
    try:
        port = int((os.getenv("PORT") or "5000").strip())
    except ValueError:
        port = 5000
    return host, port


def debug_mode():
    return (os.getenv("FLASK_DEBUG") or "0").strip().lower() in ("1", "true", "yes")


def db_connect_kwargs():
    """Return safe psycopg connection kwargs without embedding raw passwords in URLs."""
    timeout_raw = (os.getenv("DB_CONNECT_TIMEOUT") or "20").strip()
    try:
        timeout = int(timeout_raw)
    except ValueError:
        timeout = 20
    keepalive = {
        "connect_timeout": timeout,
        "prepare_threshold": None,
        "keepalives": 1,
        "keepalives_idle": 30,
        "keepalives_interval": 10,
        "keepalives_count": 5,
    }
    host = (os.getenv("DB_HOST") or "").strip()
    if host:
        port_raw = (os.getenv("DB_PORT") or "5432").strip()
        try:
            port = int(port_raw)
        except ValueError:
            port = 5432
        return {
            "host": host,
            "port": port,
            "dbname": (os.getenv("DB_NAME") or "postgres").strip(),
            "user": (os.getenv("DB_USER") or "postgres").strip(),
            "password": os.getenv("DB_PASSWORD") or "",
            "sslmode": (os.getenv("DB_SSLMODE") or "require").strip(),
            **keepalive,
        }
    database_url = (os.getenv("DATABASE_URL") or "").strip()
    if database_url:
        return {
            "conninfo": database_url,
            **keepalive,
        }
    return None


def has_postgres_config():
    return bool(db_connect_kwargs())


def smtp_env_config():
    """Return SMTP configuration from environment/`.env`, or None if credentials are blank."""
    username = (os.getenv("SMTP_USERNAME") or "").strip()
    password = "".join((os.getenv("SMTP_PASSWORD") or "").split())
    if not username or not password:
        return None
    host = (os.getenv("SMTP_HOST") or "smtp.gmail.com").strip()
    port_raw = (os.getenv("SMTP_PORT") or "587").strip()
    try:
        port = int(port_raw)
    except ValueError:
        port = 587
    use_tls = (os.getenv("SMTP_USE_TLS") or "true").strip().lower() in ("1", "true", "yes")
    from_addr = (os.getenv("SMTP_FROM") or username).strip()
    return {
        "host": host,
        "port": port,
        "use_tls": use_tls,
        "username": username,
        "password": password,
        "from_addr": from_addr,
    }
