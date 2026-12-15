import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from thaf_api.auth import initialize_bootstrap_token, router as auth_router
from thaf_api.core.database import SessionLocal, normalize_database_url
from thaf_api.core.initialization import initialize_database
from thaf_api.dashboard import router as dashboard_router
from thaf_api.inventory import router as inventory_router
from thaf_api.login_mirror import verificar_espelhamento_no_startup
from thaf_api.photos import router as photos_router
from thaf_api.resources import RESOURCES, make_resource_router, reference_router
from thaf_api.security import get_session


logger = logging.getLogger("uvicorn.error")

# O health check do Railway envia este Host; sem ele o TrustedHostMiddleware
# responde 400 e o deploy nunca fica saudável.
RAILWAY_HEALTHCHECK_HOST = "healthcheck.railway.app"


def _is_railway_private_host(host: str | None) -> bool:
    return bool(host) and host.endswith(".railway.internal")


def _configured_allowed_hosts() -> list[str]:
    hosts = []
    for host in os.getenv("ALLOWED_HOSTS", "").split(","):
        host = host.strip().removeprefix("https://").removeprefix("http://")
        host = host.split("/", 1)[0]
        if host:
            hosts.append(host)
    if not hosts and os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip():
        hosts.append(os.environ["RAILWAY_PUBLIC_DOMAIN"].strip())
    return hosts


def validate_production_configuration() -> list[str] | None:
    if os.getenv("APP_ENV", "development").strip().lower() != "production":
        return None

    if len(os.getenv("JWT_SECRET_KEY", "")) < 32:
        raise RuntimeError(
            "Em produção, JWT_SECRET_KEY deve conter pelo menos 32 caracteres."
        )
    database_url = normalize_database_url(
        os.getenv("DATABASE_URL", "sqlite:///./thaf.db")
    )
    if database_url.get_backend_name() not in {"postgresql", "mysql"}:
        raise RuntimeError(
            "A configuração de produção exige PostgreSQL ou MySQL."
        )
    if (
        database_url.get_backend_name() == "mysql"
        and str(database_url.query.get("ssl-mode", "")).upper() != "REQUIRED"
        and not _is_railway_private_host(database_url.host)
    ):
        raise RuntimeError("MySQL em produção exige ssl-mode=REQUIRED.")
    if not database_url.password or len(database_url.password) < 32:
        raise RuntimeError(
            "A senha do banco deve conter pelo menos 32 caracteres em produção."
        )

    allowed_hosts = _configured_allowed_hosts()
    if not allowed_hosts or "*" in allowed_hosts or any(
        host.startswith("*.") for host in allowed_hosts
    ):
        raise RuntimeError(
            "Defina ALLOWED_HOSTS com nomes de host explícitos em produção."
        )

    origins = [
        origin.strip()
        for origin in os.getenv("CORS_ORIGINS", "").split(",")
        if origin.strip()
    ]
    if any(origin == "*" or not origin.startswith("https://") for origin in origins):
        raise RuntimeError(
            "Em produção, CORS_ORIGINS deve conter somente origens HTTPS explícitas."
        )
    if not os.getenv("SMTP_HOST", "").strip() or not os.getenv(
        "SMTP_FROM", ""
    ).strip():
        raise RuntimeError("SMTP_HOST e SMTP_FROM são obrigatórios para MFA em produção.")
    if os.getenv("SMTP_USERNAME") and not os.getenv("SMTP_PASSWORD"):
        raise RuntimeError(
            "SMTP_PASSWORD é obrigatória quando SMTP_USERNAME está definido."
        )
    try:
        smtp_port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError as error:
        raise RuntimeError("SMTP_PORT deve ser um número entre 1 e 65535.") from error
    if not 1 <= smtp_port <= 65535:
        raise RuntimeError("SMTP_PORT deve ser um número entre 1 e 65535.")
    return allowed_hosts


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        initialize_database()
    except Exception:
        url = normalize_database_url(os.getenv("DATABASE_URL", "sqlite:///./thaf.db"))
        logger.exception(
            "Falha ao conectar/inicializar o banco (%s em %s:%s/%s). Verifique "
            "DATABASE_URL, certificado CA e se o banco aceita conexões do Railway.",
            url.get_backend_name(),
            url.host,
            url.port,
            url.database,
        )
        raise
    logger.info(
        "Banco conectado: %s", normalize_database_url(
            os.getenv("DATABASE_URL", "sqlite:///./thaf.db")
        ).render_as_string(hide_password=True)
    )
    with SessionLocal() as session:
        initialize_bootstrap_token(session)
    verificar_espelhamento_no_startup()
    yield


production_hosts = validate_production_configuration()
app = FastAPI(
    title="THAF API",
    description="API de autenticação, oficina, almoxarifado e manutenção.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None if production_hosts is not None else "/docs",
    redoc_url=None if production_hosts is not None else "/redoc",
    openapi_url=None if production_hosts is not None else "/openapi.json",
)
if production_hosts is not None:
    trusted_hosts = list(production_hosts)
    if os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_PUBLIC_DOMAIN"):
        trusted_hosts.append(RAILWAY_HEALTHCHECK_HOST)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=trusted_hosts)


@app.middleware("http")
async def apply_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = (
        "camera=(self), geolocation=(), microphone=()"
    )
    if request.url.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "no-store"
    if production_hosts is not None:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'self'; object-src 'none'; "
            "frame-ancestors 'none'; form-action 'self'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            "font-src 'self' data:; connect-src 'self'; upgrade-insecure-requests"
        )
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "").split(",")
    if origin.strip()
]
if origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )


@app.get("/health", tags=["health"])
def health(session: Session = Depends(get_session)):
    session.execute(select(1))
    return {"status": "ok"}


@app.get("/api/v1", tags=["health"])
def api_info():
    return {
        "name": "THAF API",
        "version": app.version,
        "resources": [model.__tablename__ for model in RESOURCES],
    }


app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(inventory_router)
app.include_router(reference_router)
app.include_router(photos_router)
for resource_model in RESOURCES:
    app.include_router(make_resource_router(resource_model), prefix="/api/v1")

app.mount(
    "/",
    StaticFiles(directory=Path(__file__).resolve().parent.parent / "static", html=True),
    name="frontend",
)
