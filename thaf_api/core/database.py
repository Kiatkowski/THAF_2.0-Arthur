import os
import ssl
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL, make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker


def normalize_database_url(database_url: str) -> URL:
    """Aceita URLs no formato fornecido por Railway, Aiven e Heroku.

    Remove espaços/aspas coladas por engano no painel e usa os drivers
    instalados (psycopg 3 e PyMySQL) quando a URL não indica o driver.
    """
    cleaned = database_url.strip().strip('"').strip("'").strip()
    if cleaned.startswith("postgres://"):
        cleaned = "postgresql://" + cleaned[len("postgres://") :]
    url = make_url(cleaned)
    if url.drivername == "postgresql":
        url = url.set(drivername="postgresql+psycopg")
    elif url.drivername == "mysql":
        url = url.set(drivername="mysql+pymysql")
    return url


def _ca_pem_from_environment() -> str | None:
    ca_pem = os.getenv("DATABASE_SSL_CA_PEM") or None
    if ca_pem is None:
        return None
    # Painéis como o do Railway às vezes salvam quebras de linha como "\n".
    ca_pem = ca_pem.strip().strip('"').strip("'").replace("\\n", "\n")
    return ca_pem or None


def _engine_configuration(database_url: str) -> tuple[URL, dict[str, Any]]:
    url = normalize_database_url(database_url)
    engine_options = {"pool_pre_ping": True}

    if url.get_backend_name() == "sqlite":
        engine_options["connect_args"] = {"check_same_thread": False}
    elif url.get_backend_name() == "mysql":
        query = dict(url.query)
        ssl_mode = query.pop("ssl-mode", None)
        if ssl_mode is not None:
            if str(ssl_mode).upper() != "REQUIRED":
                raise ValueError("MySQL aceita somente ssl-mode=REQUIRED.")
            ca_file = os.getenv("DATABASE_SSL_CA") or None
            ca_pem = _ca_pem_from_environment()
            if ca_file and ca_pem:
                raise ValueError(
                    "Configure somente DATABASE_SSL_CA ou DATABASE_SSL_CA_PEM."
                )
            engine_options["connect_args"] = {
                "ssl": ssl.create_default_context(cafile=ca_file, cadata=ca_pem)
            }
        url = url.set(query=query)

    return url, engine_options


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./thaf.db")
_database_url, _engine_options = _engine_configuration(DATABASE_URL)
engine = create_engine(_database_url, **_engine_options)

if _database_url.get_backend_name() == "sqlite":

    @event.listens_for(engine, "connect")
    def enable_sqlite_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


class Base(DeclarativeBase):
    pass


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def create_db() -> None:
    import thaf_api.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
