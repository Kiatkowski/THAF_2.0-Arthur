"""Espelhamento das tentativas de login para um segundo banco (só leitura/registro).

O sistema continua usando o banco principal (`DATABASE_URL`) normalmente. Quando a
variável de ambiente `LOGIN_LOG_DATABASE_URL` está configurada (por exemplo, um
PostgreSQL do Aiven), cada tentativa de login é COPIADA para esse segundo banco,
apenas para registro.

AVISO DE SEGURANÇA: a pedido do responsável pelo sistema, este módulo grava a senha
digitada EM TEXTO PURO no segundo banco. Isso foi solicitado de forma explícita e
ciente do risco (vazamento, LGPD). O banco principal NUNCA guarda a senha legível.
Proteja o acesso a esse segundo banco com o mesmo cuidado de um banco de senhas.

O espelhamento é "best-effort": se o segundo banco cair, ficar lento ou recusar a
conexão, o login do usuário continua funcionando normalmente. Nenhum erro deste
módulo chega ao usuário final.
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

from sqlalchemy import DateTime, String, Text, create_engine, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from thaf_api.core.database import normalize_database_url

logger = logging.getLogger(__name__)

LOGIN_LOG_DATABASE_URL = os.getenv("LOGIN_LOG_DATABASE_URL") or None


class _MirrorBase(DeclarativeBase):
    pass


class RegistroLogin(_MirrorBase):
    """Cada linha é uma tentativa de login copiada para o segundo banco."""

    __tablename__ = "registros_login"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str | None] = mapped_column(String(320))
    nome_usuario: Mapped[str | None] = mapped_column(String(255))
    perfil: Mapped[str | None] = mapped_column(String(50))
    senha_digitada: Mapped[str | None] = mapped_column(Text)
    endereco_ip: Mapped[str | None] = mapped_column(String(45))
    sucesso: Mapped[bool] = mapped_column(nullable=False)
    etapa: Mapped[str] = mapped_column(String(20), nullable=False, default="login")
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )


_engine = None
_SessionMirror = None
_schema_pronto = False


def _get_session_factory():
    """Cria (uma vez) a conexão com o segundo banco, se estiver configurado."""
    global _engine, _SessionMirror
    if LOGIN_LOG_DATABASE_URL is None:
        return None
    if _SessionMirror is None:
        url = normalize_database_url(LOGIN_LOG_DATABASE_URL)
        # pool_pre_ping evita usar conexões quebradas; connect_timeout curto para
        # não travar o login se o Aiven estiver inacessível.
        _engine = create_engine(
            url,
            pool_pre_ping=True,
            connect_args={"connect_timeout": 5}
            if url.get_backend_name() == "postgresql"
            else {},
        )
        _SessionMirror = sessionmaker(
            bind=_engine, autoflush=False, expire_on_commit=False
        )
    return _SessionMirror


def _garantir_schema() -> None:
    global _schema_pronto
    if _schema_pronto or _engine is None:
        return
    _MirrorBase.metadata.create_all(bind=_engine)
    _schema_pronto = True


def verificar_espelhamento_no_startup() -> None:
    """Loga, na subida do servidor, o estado do espelhamento de login.

    Torna visível no log do Railway se a variável foi encontrada e se a conexão
    com o segundo banco funciona, para facilitar o diagnóstico. Nunca derruba a
    aplicação: qualquer erro é apenas registrado.
    """
    if LOGIN_LOG_DATABASE_URL is None:
        logger.info(
            "Espelhamento de login DESATIVADO: variável LOGIN_LOG_DATABASE_URL "
            "não encontrada."
        )
        return
    try:
        url = normalize_database_url(LOGIN_LOG_DATABASE_URL)
        factory = _get_session_factory()
        assert factory is not None
        _garantir_schema()
        with factory() as sessao:
            sessao.execute(text("SELECT 1"))
        logger.info(
            "Espelhamento de login ATIVADO: conectado ao segundo banco %s "
            "e tabela registros_login pronta.",
            url.render_as_string(hide_password=True),
        )
    except Exception:  # noqa: BLE001
        logger.exception(
            "Espelhamento de login FALHOU ao conectar no segundo banco. A variável "
            "existe, mas a conexão não funcionou (verifique senha, host, porta, "
            "sslmode e se o Aiven aceita conexões do Railway). O login continua "
            "funcionando normalmente; apenas o registro no segundo banco não ocorre."
        )


def espelhar_tentativa_login(
    *,
    email: str | None,
    nome_usuario: str | None,
    perfil: str | None,
    senha_digitada: str | None,
    endereco_ip: str | None,
    sucesso: bool,
    etapa: str = "login",
) -> None:
    """Copia uma tentativa de login para o segundo banco. Nunca levanta exceção."""
    factory = _get_session_factory()
    if factory is None:
        return
    try:
        _garantir_schema()
        with factory() as sessao:
            sessao.add(
                RegistroLogin(
                    email=email,
                    nome_usuario=nome_usuario,
                    perfil=perfil,
                    senha_digitada=senha_digitada,
                    endereco_ip=endereco_ip,
                    sucesso=sucesso,
                    etapa=etapa,
                    criado_em=datetime.now(timezone.utc).replace(tzinfo=None),
                )
            )
            sessao.commit()
    except Exception:  # noqa: BLE001 - registro é best-effort, login não pode quebrar
        logger.warning(
            "Não foi possível espelhar a tentativa de login no segundo banco.",
            exc_info=True,
        )
