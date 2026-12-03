import hashlib
import hmac
import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal, get_args, get_origin, get_type_hints

import jwt
from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, EmailStr, Field, ValidationError, create_model
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.inspection import inspect
from sqlalchemy.orm import Mapped, Session

from database import SessionLocal
from init_db import initialize_database
from models import (
    AlertaEstoque,
    CalendarioPreventivo,
    ItemAlmoxarifado,
    LogAuditoria,
    Maquina,
    OrdemServico,
    Perfil,
    RegistroQuebra,
    Setor,
    SolicitacaoCompra,
    SolicitacaoServico,
    Turma,
    Usuario,
)


ACCESS_TOKEN_MINUTES = 30
MAX_PAGE_SIZE = 100
HIDDEN_FIELDS = {"senha_hash"}
SERVER_MANAGED_FIELDS = {"criado_em", "atualizado_em"}
PASSWORD_FIELD = "senha"
OWNER_FIELDS = {
    SolicitacaoServico: "solicitante_id",
    SolicitacaoCompra: "solicitante_id",
    RegistroQuebra: "usuario_id",
}
READ_ONLY_MODELS = {Perfil, LogAuditoria}
ADMIN_ONLY_MODELS = {Usuario, Turma}
STAFF_WRITE_ROLES = {"coordenador", "gestor"}
MODEL_WRITE_ROLES = {
    Setor: {"coordenador", "gestor"},
    Maquina: {"coordenador", "gestor", "professor"},
    ItemAlmoxarifado: {"coordenador", "gestor", "professor"},
    AlertaEstoque: {"coordenador", "gestor"},
    RegistroQuebra: {"coordenador", "gestor", "professor", "aluno"},
    SolicitacaoServico: {"coordenador", "gestor", "professor", "aluno"},
    OrdemServico: {"coordenador", "gestor", "professor"},
    SolicitacaoCompra: {"coordenador", "gestor", "professor", "aluno"},
    CalendarioPreventivo: {"coordenador", "gestor", "professor"},
}
RESOURCES = (
    Turma,
    Usuario,
    LogAuditoria,
    Setor,
    Maquina,
    ItemAlmoxarifado,
    AlertaEstoque,
    RegistroQuebra,
    SolicitacaoServico,
    OrdemServico,
    SolicitacaoCompra,
    CalendarioPreventivo,
    Perfil,
)


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(InputModel):
    email: EmailStr = Field(max_length=100)
    senha: str = Field(min_length=1, max_length=256)


class RegisterRequest(InputModel):
    nome_usuario: str = Field(min_length=1, max_length=100)
    email_usuario: EmailStr = Field(max_length=100)
    senha: str = Field(min_length=12, max_length=128)
    turma_id: int | None = None


class BootstrapRequest(InputModel):
    token: str = Field(min_length=1, max_length=512)
    nome_usuario: str = Field(min_length=1, max_length=100)
    email_usuario: EmailStr = Field(max_length=100)
    senha: str = Field(min_length=12, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserSummary(BaseModel):
    id_usuario: int
    nome_usuario: str
    email_usuario: str
    perfil: str
    turma_id: int | None


class PageResponse(BaseModel):
    items: list[dict]
    total: int
    limit: int
    offset: int


def get_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _secret_key() -> str:
    secret = os.getenv("JWT_SECRET_KEY", "")
    if len(secret) < 32:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="JWT_SECRET_KEY deve conter pelo menos 32 caracteres.",
        )
    return secret


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=64
    )
    return f"scrypt${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, salt_hex, digest_hex = stored_hash.split("$", 2)
        if algorithm != "scrypt":
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.scrypt(
            password.encode("utf-8"), salt=salt, n=2**14, r=8, p=1, dklen=len(expected)
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def _create_access_token(user: Usuario, role: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(user.id_usuario),
            "role": role,
            "iat": now,
            "exp": now + timedelta(minutes=ACCESS_TOKEN_MINUTES),
        },
        _secret_key(),
        algorithm="HS256",
    )


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
) -> Usuario:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticação necessária.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = jwt.decode(credentials.credentials, _secret_key(), algorithms=["HS256"])
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None
    user = session.get(Usuario, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário não encontrado.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def _user_role(session: Session, user: Usuario) -> str:
    role = session.scalar(
        select(Perfil.nome_perfil).where(Perfil.id_perfil == user.perfil_id)
    )
    if role is None:
        raise HTTPException(status_code=403, detail="Perfil de usuário inválido.")
    return role.lower()


def _audit(
    session: Session,
    user: Usuario,
    request: Request,
    action: str,
) -> None:
    session.add(
        LogAuditoria(
            usuario_id=user.id_usuario,
            acao=action,
            endereco_ip=request.client.host if request.client else None,
        )
    )


def _model_annotations(model):
    annotations = get_type_hints(model)
    return {
        name: get_args(annotation)[0]
        if get_origin(annotation) is Mapped
        else annotation
        for name, annotation in annotations.items()
    }


def _request_schemas(model):
    mapper = inspect(model)
    annotations = _model_annotations(model)
    create_fields = {}
    update_fields = {}

    for column in mapper.columns:
        name = column.key
        if (
            column.primary_key
            or name in HIDDEN_FIELDS
            or name in SERVER_MANAGED_FIELDS
        ):
            continue

        annotation = annotations[name]
        if getattr(column.type, "enums", None):
            annotation = Literal.__getitem__(tuple(column.type.enums))
        elif model is Perfil and name == "nome_perfil":
            annotation = Literal["coordenador", "gestor", "professor", "aluno"]
        elif model is Usuario and name == "email_usuario":
            annotation = EmailStr
        if column.nullable:
            annotation = annotation | None
            create_default = None
        elif column.default is not None or column.server_default is not None:
            create_default = None
        else:
            create_default = ...

        if model in OWNER_FIELDS and name == OWNER_FIELDS[model]:
            create_default = None

        constraints = {}
        if model is Usuario and name == "email_usuario":
            constraints["max_length"] = 100
        if (model, name) in {
            (ItemAlmoxarifado, "quantidade_atual"),
            (ItemAlmoxarifado, "estoque_minimo"),
        }:
            constraints["ge"] = 0
        elif (model, name) in {
            (OrdemServico, "quantidade_pessoas"),
            (SolicitacaoCompra, "quantidade_solicitacao"),
        }:
            constraints["ge"] = 1
        create_default = (
            Field(default=create_default, **constraints)
            if constraints
            else create_default
        )
        update_default = Field(default=None, **constraints) if constraints else None
        create_fields[name] = (annotation, create_default)
        update_fields[name] = (annotation | None, update_default)

    if model is Usuario:
        create_fields[PASSWORD_FIELD] = (
            str,
            Field(min_length=12, max_length=128),
        )
        update_fields[PASSWORD_FIELD] = (
            str | None,
            Field(default=None, min_length=12, max_length=128),
        )

    config = ConfigDict(extra="forbid")
    create_schema = create_model(
        f"{model.__name__}Create", __config__=config, **create_fields
    )
    update_schema = create_model(
        f"{model.__name__}Update", __config__=config, **update_fields
    )
    response_fields = {}
    for column in mapper.columns:
        if column.key in HIDDEN_FIELDS:
            continue
        annotation = annotations[column.key]
        if column.nullable:
            annotation = annotation | None
        response_fields[column.key] = (annotation, ...)
    response_schema = create_model(
        f"{model.__name__}Response",
        __config__=ConfigDict(from_attributes=True),
        **response_fields,
    )
    return create_schema, update_schema, response_schema


def _make_resource_router(model):
    from fastapi import APIRouter

    router = APIRouter(prefix=f"/{model.__tablename__}", tags=[model.__tablename__])
    create_schema, update_schema, response_schema = _request_schemas(model)
    primary_key = inspect(model).primary_key[0]
    key_name = primary_key.key
    table = inspect(model).local_table

    def require_write_permission(
        user: Usuario, session: Session, *, creating: bool = False
    ) -> str:
        role = _user_role(session, user)
        if model in READ_ONLY_MODELS:
            raise HTTPException(status_code=405, detail="Este recurso é somente leitura.")
        if model in ADMIN_ONLY_MODELS:
            allowed = role == "coordenador"
        else:
            allowed = role in MODEL_WRITE_ROLES.get(model, STAFF_WRITE_ROLES)
        if role == "aluno" and not creating:
            allowed = False
        if not allowed:
            raise HTTPException(status_code=403, detail="Sem permissão para esta operação.")
        return role

    def require_read_permission(user: Usuario, session: Session) -> str:
        role = _user_role(session, user)
        if model is LogAuditoria and role not in STAFF_WRITE_ROLES:
            raise HTTPException(status_code=403, detail="Sem permissão para consultar auditoria.")
        if model is Usuario and role not in {"coordenador", "gestor"}:
            raise HTTPException(status_code=403, detail="Sem permissão para consultar usuários.")
        return role

    def flush_or_conflict(session: Session):
        try:
            session.flush()
        except IntegrityError:
            session.rollback()
            raise HTTPException(
                status_code=409,
                detail="A operação viola uma restrição de integridade ou uma referência existente.",
            ) from None

    def validate_payload(schema, payload):
        try:
            return schema.model_validate(payload).model_dump(exclude_unset=True)
        except ValidationError as error:
            raise HTTPException(
                status_code=422, detail=jsonable_encoder(error.errors())
            ) from None

    def commit_or_conflict(session: Session):
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise HTTPException(
                status_code=409,
                detail="A operação viola uma restrição de integridade ou uma referência existente.",
            ) from None

    def list_items(
        limit: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
        offset: int = Query(default=0, ge=0),
        q: str | None = Query(default=None, min_length=1, max_length=100),
        session: Session = Depends(get_session),
        user: Usuario = Depends(get_current_user),
    ):
        role = require_read_permission(user, session)
        query = select(model)
        count_query = select(func.count()).select_from(model)
        owner_field = OWNER_FIELDS.get(model)
        if role == "aluno" and owner_field:
            condition = getattr(model, owner_field) == user.id_usuario
            query = query.where(condition)
            count_query = count_query.where(condition)
        if role == "aluno" and model is Usuario:
            query = query.where(Usuario.id_usuario == user.id_usuario)
            count_query = count_query.where(Usuario.id_usuario == user.id_usuario)
        if q:
            searchable = [
                cast(table.c[column.key], String).ilike(f"%{q}%")
                for column in table.columns
                if isinstance(column.type, String)
            ]
            if searchable:
                condition = or_(*searchable)
                query = query.where(condition)
                count_query = count_query.where(condition)
        total = session.scalar(count_query) or 0
        rows = session.scalars(
            query.order_by(primary_key).limit(limit).offset(offset)
        ).all()
        return {
            "items": [response_schema.model_validate(row).model_dump(mode="json") for row in rows],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    def get_item(
        item_id: int,
        session: Session = Depends(get_session),
        user: Usuario = Depends(get_current_user),
    ):
        role = require_read_permission(user, session)
        item = session.get(model, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Registro não encontrado.")
        owner_field = OWNER_FIELDS.get(model)
        if role == "aluno" and owner_field and getattr(item, owner_field) != user.id_usuario:
            raise HTTPException(status_code=404, detail="Registro não encontrado.")
        if role == "aluno" and model is Usuario and item.id_usuario != user.id_usuario:
            raise HTTPException(status_code=404, detail="Registro não encontrado.")
        return response_schema.model_validate(item)

    def create_item(
        request: Request,
        payload: dict = Body(...),
        session: Session = Depends(get_session),
        user: Usuario = Depends(get_current_user),
    ):
        role = require_write_permission(user, session, creating=True)
        values = validate_payload(create_schema, payload)

        owner_field = OWNER_FIELDS.get(model)
        if owner_field and role == "aluno":
            values[owner_field] = user.id_usuario
        elif owner_field and values.get(owner_field) is None:
            raise HTTPException(
                status_code=422,
                detail=f"O campo {owner_field} é obrigatório para este perfil.",
            )
        if model is Usuario:
            password = values.pop(PASSWORD_FIELD)
            values["senha_hash"] = _hash_password(password)

        item = model(**values)
        if model is Usuario:
            item.email_usuario = item.email_usuario.lower()
        session.add(item)
        flush_or_conflict(session)
        _audit(session, user, request, f"Criou {model.__tablename__} #{getattr(item, key_name)}")
        commit_or_conflict(session)
        session.refresh(item)
        return response_schema.model_validate(item)

    def update_item(
        item_id: int,
        request: Request,
        payload: dict = Body(...),
        session: Session = Depends(get_session),
        user: Usuario = Depends(get_current_user),
    ):
        require_write_permission(user, session)
        item = session.get(model, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Registro não encontrado.")
        values = validate_payload(update_schema, payload)
        if not values:
            raise HTTPException(status_code=422, detail="Informe ao menos um campo.")
        if model is Usuario and values.get("perfil_id") is not None:
            new_role = session.scalar(
                select(Perfil.nome_perfil).where(Perfil.id_perfil == values["perfil_id"])
            )
            if (
                _user_role(session, item) == "coordenador"
                and (new_role is None or new_role.lower() != "coordenador")
            ):
                coordinator_count = session.scalar(
                    select(func.count(Usuario.id_usuario))
                    .join(Perfil, Usuario.perfil_id == Perfil.id_perfil)
                    .where(func.lower(Perfil.nome_perfil) == "coordenador")
                )
                if coordinator_count <= 1:
                    raise HTTPException(
                        status_code=409,
                        detail="O sistema precisa manter ao menos um coordenador.",
                    )
        for field, value in values.items():
            if field == PASSWORD_FIELD:
                setattr(item, "senha_hash", _hash_password(value))
                continue
            column = table.c[field]
            if value is None and not column.nullable:
                raise HTTPException(
                    status_code=422,
                    detail=f"O campo {field} não aceita valor nulo.",
                )
            if model is Usuario and field == "email_usuario":
                value = value.lower()
            setattr(item, field, value)
        flush_or_conflict(session)
        _audit(session, user, request, f"Atualizou {model.__tablename__} #{item_id}")
        commit_or_conflict(session)
        session.refresh(item)
        return response_schema.model_validate(item)

    def delete_item(
        item_id: int,
        request: Request,
        session: Session = Depends(get_session),
        user: Usuario = Depends(get_current_user),
    ):
        role = require_write_permission(user, session)
        item = session.get(model, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Registro não encontrado.")
        if model is Usuario and item.id_usuario == user.id_usuario:
            raise HTTPException(status_code=409, detail="Não é permitido excluir a própria conta.")
        if model is Usuario and _user_role(session, item) == "coordenador":
            coordinators = session.scalar(
                select(func.count(Usuario.id_usuario))
                .join(Perfil, Usuario.perfil_id == Perfil.id_perfil)
                .where(func.lower(Perfil.nome_perfil) == "coordenador")
            )
            if coordinators <= 1:
                raise HTTPException(
                    status_code=409, detail="O sistema precisa manter ao menos um coordenador."
                )
        session.delete(item)
        _audit(
            session,
            user,
            request,
            f"Removeu {model.__tablename__} #{item_id} (perfil {role})",
        )
        commit_or_conflict(session)
        return {"detail": "Registro removido."}

    list_items.__annotations__["return"] = PageResponse
    get_item.__annotations__["return"] = response_schema
    create_item.__annotations__["payload"] = create_schema
    create_item.__annotations__["return"] = response_schema
    update_item.__annotations__["payload"] = update_schema
    update_item.__annotations__["return"] = response_schema
    router.get("", response_model=PageResponse)(list_items)
    router.get("/{item_id}", response_model=response_schema)(get_item)
    if model not in READ_ONLY_MODELS:
        router.post("", response_model=response_schema, status_code=201)(create_item)
        router.patch("/{item_id}", response_model=response_schema)(update_item)
        router.delete("/{item_id}")(delete_item)
    return router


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


@app.post("/api/v1/auth/bootstrap", response_model=TokenResponse, tags=["auth"])
def bootstrap(payload: BootstrapRequest, session: Session = Depends(get_session)):
    expected_token = os.getenv("BOOTSTRAP_TOKEN", "")
    if not expected_token or not hmac.compare_digest(payload.token, expected_token):
        raise HTTPException(status_code=403, detail="Token de inicialização inválido.")
    _secret_key()

    coordinator_exists = session.scalar(
        select(func.count(Usuario.id_usuario))
        .join(Perfil, Usuario.perfil_id == Perfil.id_perfil)
        .where(func.lower(Perfil.nome_perfil) == "coordenador")
    )
    if coordinator_exists:
        raise HTTPException(status_code=409, detail="A conta inicial já foi criada.")
    if session.scalar(
        select(Usuario.id_usuario).where(
            func.lower(Usuario.email_usuario) == payload.email_usuario.lower()
        )
    ):
        raise HTTPException(status_code=409, detail="Este e-mail já está cadastrado.")

    profile_id = session.scalar(
        select(Perfil.id_perfil).where(func.lower(Perfil.nome_perfil) == "coordenador")
    )
    if profile_id is None:
        raise HTTPException(status_code=503, detail="Perfis do sistema não foram inicializados.")
    user = Usuario(
        perfil_id=profile_id,
        nome_usuario=payload.nome_usuario,
        email_usuario=payload.email_usuario.lower(),
        senha_hash=_hash_password(payload.senha),
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="Não foi possível criar a conta inicial.") from None
    session.refresh(user)
    return TokenResponse(
        access_token=_create_access_token(user, "coordenador"),
        expires_in=ACCESS_TOKEN_MINUTES * 60,
    )


@app.post("/api/v1/auth/register", response_model=TokenResponse, status_code=201, tags=["auth"])
def register(payload: RegisterRequest, session: Session = Depends(get_session)):
    _secret_key()
    if session.scalar(
        select(Usuario.id_usuario).where(
            func.lower(Usuario.email_usuario) == payload.email_usuario.lower()
        )
    ):
        raise HTTPException(status_code=409, detail="Este e-mail já está cadastrado.")
    profile_id = session.scalar(
        select(Perfil.id_perfil).where(func.lower(Perfil.nome_perfil) == "aluno")
    )
    if profile_id is None:
        raise HTTPException(status_code=503, detail="Perfis do sistema não foram inicializados.")
    user = Usuario(
        perfil_id=profile_id,
        turma_id=payload.turma_id,
        nome_usuario=payload.nome_usuario,
        email_usuario=payload.email_usuario.lower(),
        senha_hash=_hash_password(payload.senha),
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="E-mail ou turma já cadastrado(a).") from None
    session.refresh(user)
    return TokenResponse(
        access_token=_create_access_token(user, "aluno"),
        expires_in=ACCESS_TOKEN_MINUTES * 60,
    )


@app.post("/api/v1/auth/login", response_model=TokenResponse, tags=["auth"])
def login(payload: LoginRequest, session: Session = Depends(get_session)):
    user = session.scalar(
        select(Usuario).where(
            func.lower(Usuario.email_usuario) == payload.email.lower()
        )
    )
    if user is None or not _verify_password(payload.senha, user.senha_hash):
        raise HTTPException(
            status_code=401,
            detail="E-mail ou senha inválidos.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    role = _user_role(session, user)
    return TokenResponse(
        access_token=_create_access_token(user, role),
        expires_in=ACCESS_TOKEN_MINUTES * 60,
    )


@app.get("/api/v1/auth/me", response_model=UserSummary, tags=["auth"])
def me(
    user: Usuario = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    return UserSummary(
        id_usuario=user.id_usuario,
        nome_usuario=user.nome_usuario,
        email_usuario=user.email_usuario,
        perfil=_user_role(session, user),
        turma_id=user.turma_id,
    )


@app.get("/api/v1", tags=["health"])
def api_info():
    return {
        "name": "THAF API",
        "version": app.version,
        "resources": [model.__tablename__ for model in RESOURCES],
    }


for resource_model in RESOURCES:
    app.include_router(_make_resource_router(resource_model), prefix="/api/v1")

app.mount(
    "/",
    StaticFiles(directory=Path(__file__).parent / "static", html=True),
    name="frontend",
)
