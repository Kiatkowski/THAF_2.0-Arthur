from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from thaf_api.core.database import Base


class LogAuditoria(Base):
    __tablename__ = "logs_auditoria"
    __table_args__ = (Index("ix_logs_auditoria_ip_criado", "endereco_ip", "criado_em"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="CASCADE"), nullable=False
    )
    acao: Mapped[str] = mapped_column(Text, nullable=False)
    endereco_ip: Mapped[str | None] = mapped_column(String(45))
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )


class TentativaLogin(Base):
    __tablename__ = "tentativas_login"
    __table_args__ = (
        Index("ix_tentativas_login_email_data", "email_hash", "criado_em"),
        Index("ix_tentativas_login_ip_data", "endereco_ip", "criado_em"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="SET NULL")
    )
    email_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    endereco_ip: Mapped[str | None] = mapped_column(String(45))
    sucesso: Mapped[bool] = mapped_column(nullable=False)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
