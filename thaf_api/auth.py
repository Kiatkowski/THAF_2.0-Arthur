import hashlib
import hmac
import math
import os
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Perfil, TentativaLogin, Usuario
from thaf_api.schemas import (
    BootstrapRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserSummary,
)
from thaf_api.security import (
    ACCESS_TOKEN_MINUTES,
    create_access_token,
    get_current_user,
    get_session,
    hash_password,
    secret_key,
    user_role,
    verify_password,
    write_audit,
)


router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
LOGIN_WINDOW = timedelta(minutes=15)
MAX_FAILED_LOGINS = 5


def _email_hash(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()


def _record_login_attempt(
    session: Session,
    request: Request,
    email_hash: str,
    user: Usuario | None,
    successful: bool,
) -> None:
    session.add(
        TentativaLogin(
            usuario_id=user.id_usuario if user else None,
            email_hash=email_hash,
            endereco_ip=request.client.host if request.client else None,
            sucesso=successful,
        )
    )


def _login_failure_conditions(
    email_hash: str,
    address: str | None,
    now: datetime,
):
    conditions = [
        TentativaLogin.sucesso.is_(False),
        TentativaLogin.criado_em >= now - LOGIN_WINDOW,
    ]
    identity_conditions = [TentativaLogin.email_hash == email_hash]
    if address:
        identity_conditions.append(TentativaLogin.endereco_ip == address)
    return [*conditions, or_(*identity_conditions)]


def _login_failure_count(
    session: Session,
    email_hash: str,
    address: str | None,
    now: datetime,
) -> int:
    return session.scalar(
        select(func.count(TentativaLogin.id)).where(
            *_login_failure_conditions(email_hash, address, now)
        )
    ) or 0


def _retry_after_seconds(
    session: Session,
    email_hash: str,
    address: str | None,
    now: datetime,
) -> int:
    conditions = _login_failure_conditions(email_hash, address, now)
    count = session.scalar(
        select(func.count(TentativaLogin.id)).where(*conditions)
    ) or 0
    failures_to_expire = max(1, count - MAX_FAILED_LOGINS + 1)
    next_expiration = session.scalar(
        select(TentativaLogin.criado_em)
        .where(*conditions)
        .order_by(TentativaLogin.criado_em)
        .offset(failures_to_expire - 1)
        .limit(1)
    )
    if next_expiration is None:
        return int(LOGIN_WINDOW.total_seconds())
    return max(
        1,
        math.ceil(
            (next_expiration + LOGIN_WINDOW - now).total_seconds()
        ),
    )


@router.post("/bootstrap", response_model=TokenResponse)
def bootstrap(
    payload: BootstrapRequest,
    request: Request,
    session: Session = Depends(get_session),
):
    expected_token = os.getenv("BOOTSTRAP_TOKEN", "")
    if not expected_token or not hmac.compare_digest(payload.token, expected_token):
        raise HTTPException(status_code=403, detail="Token de inicialização inválido.")
    secret_key()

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
        senha_hash=hash_password(payload.senha),
    )
    session.add(user)
    try:
        session.flush()
        write_audit(session, user, request, "Criou a conta inicial de coordenador")
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="Não foi possível criar a conta inicial.") from None
    session.refresh(user)
    return TokenResponse(
        access_token=create_access_token(user, "coordenador"),
        expires_in=ACCESS_TOKEN_MINUTES * 60,
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(
    payload: RegisterRequest,
    request: Request,
    session: Session = Depends(get_session),
):
    secret_key()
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
        senha_hash=hash_password(payload.senha),
    )
    session.add(user)
    try:
        session.flush()
        write_audit(session, user, request, "Criou uma conta de aluno")
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="E-mail ou turma já cadastrado(a).") from None
    session.refresh(user)
    return TokenResponse(
        access_token=create_access_token(user, "aluno"),
        expires_in=ACCESS_TOKEN_MINUTES * 60,
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    session: Session = Depends(get_session),
):
    secret_key()
    normalized_email = payload.email.strip().lower()
    email_hash = _email_hash(normalized_email)
    address = request.client.host if request.client else None
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    failure_count = _login_failure_count(
        session, email_hash, address, now
    )
    user = session.scalar(
        select(Usuario).where(
            func.lower(Usuario.email_usuario) == normalized_email
        )
    )
    if failure_count >= MAX_FAILED_LOGINS:
        _record_login_attempt(session, request, email_hash, user, False)
        session.commit()
        retry_after = _retry_after_seconds(
            session, email_hash, address, now
        )
        raise HTTPException(
            status_code=429,
            detail="Muitas tentativas de acesso. Aguarde antes de tentar novamente.",
            headers={"Retry-After": str(retry_after)},
        )
    if user is None or not verify_password(payload.senha, user.senha_hash):
        _record_login_attempt(session, request, email_hash, user, False)
        session.commit()
        raise HTTPException(
            status_code=401,
            detail="E-mail ou senha inválidos.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    role = user_role(session, user)
    _record_login_attempt(session, request, email_hash, user, True)
    session.commit()
    return TokenResponse(
        access_token=create_access_token(user, role),
        expires_in=ACCESS_TOKEN_MINUTES * 60,
    )


@router.get("/me", response_model=UserSummary)
def me(
    user: Usuario = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    return UserSummary(
        id_usuario=user.id_usuario,
        nome_usuario=user.nome_usuario,
        email_usuario=user.email_usuario,
        perfil=user_role(session, user),
        turma_id=user.turma_id,
    )
