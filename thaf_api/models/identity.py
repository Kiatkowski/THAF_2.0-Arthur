from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from thaf_api.core.database import Base


class Perfil(Base):
    __tablename__ = "perfis"
    __table_args__ = (
        CheckConstraint(
            "LOWER(nome_perfil) IN ('coordenador', 'gestor', 'professor', 'aluno')",
            name="ck_perfis_nome_perfil",
        ),
    )

    id_perfil: Mapped[int] = mapped_column(primary_key=True)
    nome_perfil: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    descricao_perfil: Mapped[str | None] = mapped_column(Text)


class Turma(Base):
    __tablename__ = "turmas"

    id_turma: Mapped[int] = mapped_column(primary_key=True)
    codigo_turma: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    periodo_turma: Mapped[str] = mapped_column(String(20), nullable=False)


class Usuario(Base):
    __tablename__ = "usuarios"

    id_usuario: Mapped[int] = mapped_column(primary_key=True)
    perfil_id: Mapped[int] = mapped_column(
        ForeignKey("perfis.id_perfil", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    turma_id: Mapped[int | None] = mapped_column(
        ForeignKey("turmas.id_turma", ondelete="SET NULL", onupdate="CASCADE")
    )
    nome_usuario: Mapped[str] = mapped_column(String(100), nullable=False)
    email_usuario: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    senha_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
