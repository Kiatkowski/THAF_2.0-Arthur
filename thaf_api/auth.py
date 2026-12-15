import hashlib
import hmac
import logging
import math
import os
import secrets
import smtplib
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from thaf_api.models import (
    EmailMfaChallenge,
    LogAuditoria,
    Perfil,
    TentativaLogin,
    Turma,
    Usuario,
)
from thaf_api.schemas import (
    BootstrapRequest,
    LoginRequest,
    MfaChallengeResponse,
    MfaVerifyRequest,
    RegisterRequest,
    TokenResponse,
    TurmaOption,
    UserSummary,
)
from thaf_api.email_mfa import send_login_code
from thaf_api.login_mirror import espelhar_tentativa_login
from thaf_api.security import (
    ACCESS_TOKEN_MINUTES,
    create_access_token,
    get_current_user,
    get_session,
    hash_password,
    password_hash_needs_rehash,
    secret_key,
    user_role,
    verify_password,
    write_audit,
)


router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
LOGIN_WINDOW = timedelta(minutes=15)
MAX_FAILED_LOGINS = 5
MFA_ROLES = {"coordenador", "gestor"}
MFA_CODE_TTL = timedelta(minutes=10)
MFA_MAX_ATTEMPTS = 5
MAX_SIGNUPS_PER_IP_PER_HOUR = 20
logger = logging.getLogger(__name__)
_bootstrap_token: str | None = None


def _email_hash(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()


def _coordinator_exists(session: Session) -> bool:
    return bool(
        session.scalar(
            select(func.count(Usuario.id_usuario))
            .join(Perfil, Usuario.perfil_id == Perfil.id_perfil)
            .where(func.lower(Perfil.nome_perfil) == "coordenador")
        )
    )


def initialize_bootstrap_token(session: Session) -> None:
    global _bootstrap_token
    if _coordinator_exists(session):
        _bootstrap_token = None
        return

    _bootstrap_token = secrets.token_urlsafe(32)
    logger.warning(
        "Token de uso único para configurar o primeiro coordenador: %s",
        _bootstrap_token,
    )


def _record_login_attempt(
    session: Session,
    request: Request,
    email_hash: str,
    user: Usuario | None,
    successful: bool,
    *,
    email: str | None = None,
    senha_digitada: str | None = None,
    etapa: str = "login",
) -> None:
    endereco_ip = request.client.host if request.client else None
    session.add(
        TentativaLogin(
            usuario_id=user.id_usuario if user else None,
            email_hash=email_hash,
            endereco_ip=endereco_ip,
            sucesso=successful,
        )
    )
    # Espelha a tentativa para o segundo banco (best-effort, nunca quebra o login).
    espelhar_tentativa_login(
        email=email or (user.email_usuario if user else None),
        nome_usuario=user.nome_usuario if user else None,
        perfil=user_role(session, user) if user else None,
        senha_digitada=senha_digitada,
        endereco_ip=endereco_ip,
        sucesso=successful,
        etapa=etapa,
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


def _mfa_code_hash(challenge_id: str, code: str) -> str:
    key = secret_key().encode("utf-8")
    message = f"{challenge_id}:{code}".encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def _start_email_mfa(
    session: Session,
    user: Usuario,
) -> MfaChallengeResponse:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    session.execute(
        delete(EmailMfaChallenge).where(
            EmailMfaChallenge.expires_at < now - timedelta(days=1)
        )
    )
    recent_challenge = session.scalar(
        select(EmailMfaChallenge.challenge_id).where(
            EmailMfaChallenge.usuario_id == user.id_usuario,
            EmailMfaChallenge.criado_em >= now - timedelta(minutes=1),
        )
    )
    if recent_challenge:
        raise HTTPException(
            status_code=429,
            detail="Um código foi enviado recentemente. Aguarde antes de solicitar outro.",
            headers={"Retry-After": "60"},
        )

    session.execute(
        update(EmailMfaChallenge)
        .where(
            EmailMfaChallenge.usuario_id == user.id_usuario,
            EmailMfaChallenge.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    challenge_id = secrets.token_urlsafe(32)
    code = f"{secrets.randbelow(1_000_000):06}"
    challenge = EmailMfaChallenge(
        challenge_id=challenge_id,
        usuario_id=user.id_usuario,
        code_hash=_mfa_code_hash(challenge_id, code),
        expires_at=now + MFA_CODE_TTL,
    )
    session.add(challenge)
    session.commit()
    try:
        send_login_code(user.email_usuario, code)
    except (OSError, RuntimeError, smtplib.SMTPException):
        challenge.consumed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        session.commit()
        raise HTTPException(
            status_code=503,
            detail="Não foi possível enviar o código de verificação.",
        ) from None
    return MfaChallengeResponse(
        challenge_id=challenge_id,
        expires_in=int(MFA_CODE_TTL.total_seconds()),
    )


def _check_registration_rate_limit(
    session: Session,
    request: Request,
    now: datetime,
) -> None:
    address = request.client.host if request.client else None
    if not address:
        return
    conditions = (
        LogAuditoria.endereco_ip == address,
        LogAuditoria.acao == "Criou uma conta de aluno",
        LogAuditoria.criado_em >= now - timedelta(hours=1),
    )
    count = session.scalar(
        select(func.count(LogAuditoria.id)).where(*conditions)
    ) or 0
    if count < MAX_SIGNUPS_PER_IP_PER_HOUR:
        return
    oldest_attempt = session.scalar(
        select(LogAuditoria.criado_em)
        .where(*conditions)
        .order_by(LogAuditoria.criado_em)
        .limit(1)
    )
    retry_after = (
        max(
            1,
            math.ceil(
                (oldest_attempt + timedelta(hours=1) - now).total_seconds()
            ),
        )
        if oldest_attempt
        else 3600
    )
    raise HTTPException(
        status_code=429,
        detail="Limite de cadastros por endereço atingido. Tente novamente mais tarde.",
        headers={"Retry-After": str(retry_after)},
    )


@router.post(
    "/bootstrap",
    response_model=TokenResponse | MfaChallengeResponse,
)
def bootstrap(
    payload: BootstrapRequest,
    request: Request,
    session: Session = Depends(get_session),
):
    global _bootstrap_token
    if not _bootstrap_token or not hmac.compare_digest(
        payload.token, _bootstrap_token
    ):
        raise HTTPException(status_code=403, detail="Token de inicialização inválido.")
    secret_key()

    if _coordinator_exists(session):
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
    _bootstrap_token = None
    if os.getenv("APP_ENV", "development").strip().lower() == "production":
        return _start_email_mfa(session, user)
    return TokenResponse(
        access_token=create_access_token(user, "coordenador"),
        expires_in=ACCESS_TOKEN_MINUTES * 60,
    )


@router.get("/bootstrap/status")
def bootstrap_status(session: Session = Depends(get_session)):
    """Informa se a configuração do primeiro coordenador ainda está disponível."""
    return {"disponivel": bool(_bootstrap_token) and not _coordinator_exists(session)}


@router.get("/turmas", response_model=list[TurmaOption])
def list_turmas(session: Session = Depends(get_session)):
    """Lista pública das turmas para a seleção no cadastro."""
    rows = session.execute(
        select(Turma.id_turma, Turma.codigo_turma, Turma.periodo_turma).order_by(
            Turma.codigo_turma
        )
    ).all()
    return [
        TurmaOption(id_turma=r.id_turma, codigo_turma=r.codigo_turma, periodo_turma=r.periodo_turma)
        for r in rows
    ]


@router.post("/register", response_model=TokenResponse, status_code=201)
def register(
    payload: RegisterRequest,
    request: Request,
    session: Session = Depends(get_session),
):
    secret_key()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    _check_registration_rate_limit(session, request, now)
    if session.scalar(
        select(Usuario.id_usuario).where(
            func.lower(Usuario.email_usuario) == payload.email_usuario.lower()
        )
    ):
        raise HTTPException(status_code=409, detail="Este e-mail já está cadastrado.")
    if payload.turma_id is not None and session.get(Turma, payload.turma_id) is None:
        raise HTTPException(status_code=422, detail="Turma selecionada não existe.")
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


@router.post(
    "/login",
    response_model=TokenResponse | MfaChallengeResponse,
)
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
        _record_login_attempt(
            session, request, email_hash, user, False,
            email=normalized_email, senha_digitada=payload.senha,
        )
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
        _record_login_attempt(
            session, request, email_hash, user, False,
            email=normalized_email, senha_digitada=payload.senha,
        )
        session.commit()
        raise HTTPException(
            status_code=401,
            detail="E-mail ou senha inválidos.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if password_hash_needs_rehash(user.senha_hash):
        user.senha_hash = hash_password(payload.senha)

    role = user_role(session, user)
    if os.getenv("APP_ENV", "development").strip().lower() == "production" and role in MFA_ROLES:
        # Credenciais válidas, mas falta a 2ª etapa (MFA). Espelha agora porque é aqui
        # que a senha digitada está disponível.
        espelhar_tentativa_login(
            email=normalized_email,
            nome_usuario=user.nome_usuario,
            perfil=role,
            senha_digitada=payload.senha,
            endereco_ip=address,
            sucesso=True,
            etapa="login_aguardando_mfa",
        )
        return _start_email_mfa(session, user)
    _record_login_attempt(
        session, request, email_hash, user, True,
        email=normalized_email, senha_digitada=payload.senha,
    )
    session.commit()
    return TokenResponse(
        access_token=create_access_token(user, role),
        expires_in=ACCESS_TOKEN_MINUTES * 60,
    )


@router.post("/mfa/verify", response_model=TokenResponse)
def verify_mfa(
    payload: MfaVerifyRequest,
    request: Request,
    session: Session = Depends(get_session),
):
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    challenge = session.scalar(
        select(EmailMfaChallenge)
        .where(EmailMfaChallenge.challenge_id == payload.challenge_id)
        .with_for_update()
    )
    if (
        challenge is None
        or challenge.consumed_at is not None
        or challenge.expires_at <= now
        or challenge.attempts >= MFA_MAX_ATTEMPTS
    ):
        raise HTTPException(status_code=401, detail="Código inválido ou expirado.")

    actual_hash = _mfa_code_hash(payload.challenge_id, payload.code)
    if not hmac.compare_digest(challenge.code_hash, actual_hash):
        challenge.attempts += 1
        if challenge.attempts >= MFA_MAX_ATTEMPTS:
            challenge.consumed_at = now
        session.commit()
        raise HTTPException(status_code=401, detail="Código inválido ou expirado.")

    challenge.consumed_at = now
    user = session.get(Usuario, challenge.usuario_id)
    if user is None:
        session.commit()
        raise HTTPException(status_code=401, detail="Código inválido ou expirado.")
    role = user_role(session, user)
    if role not in MFA_ROLES:
        session.commit()
        raise HTTPException(status_code=401, detail="Código inválido ou expirado.")
    _record_login_attempt(
        session, request, _email_hash(user.email_usuario), user, True,
        email=user.email_usuario, etapa="mfa",
    )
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
