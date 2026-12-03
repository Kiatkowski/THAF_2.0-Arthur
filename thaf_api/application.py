import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session

from init_db import initialize_database
from thaf_api.auth import router as auth_router
from thaf_api.resources import RESOURCES, make_resource_router
from thaf_api.security import get_session


@asynccontextmanager
async def lifespan(_app: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="THAF API",
    description="API de autenticação, oficina, almoxarifado e manutenção.",
    version="1.0.0",
    lifespan=lifespan,
)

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
for resource_model in RESOURCES:
    app.include_router(make_resource_router(resource_model), prefix="/api/v1")

app.mount(
    "/",
    StaticFiles(directory=Path(__file__).resolve().parent.parent / "static", html=True),
    name="frontend",
)
