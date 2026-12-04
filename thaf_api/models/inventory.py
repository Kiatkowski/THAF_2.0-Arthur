from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from thaf_api.core.database import Base


class Setor(Base):
    __tablename__ = "setores"

    id_setor: Mapped[int] = mapped_column(primary_key=True)
    nome_setor: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    descricao_setor: Mapped[str | None] = mapped_column(Text)


class Maquina(Base):
    __tablename__ = "maquinas"

    id_maquina: Mapped[int] = mapped_column(primary_key=True)
    setor_id: Mapped[int] = mapped_column(
        ForeignKey("setores.id_setor", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    tag_maquina: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    nome_maquina: Mapped[str] = mapped_column(String(100), nullable=False)
    status_vivo: Mapped[str] = mapped_column(
        Enum(
            "Operando",
            "Manutenção",
            "Parado",
            "Crítico",
            name="maquina_status",
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
        default="Operando",
        server_default=text("'Operando'"),
    )
    ultima_manutencao: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class ItemAlmoxarifado(Base):
    __tablename__ = "itens_almoxarifado"

    id_ferramenta: Mapped[int] = mapped_column(primary_key=True)
    nome_ferramenta: Mapped[str] = mapped_column(String(100), nullable=False)
    dimensao_ferramenta: Mapped[str | None] = mapped_column(String(50))
    quantidade_atual: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    estoque_minimo: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    unidade_medida: Mapped[str | None] = mapped_column(
        String(10), default="UN", server_default=text("'UN'")
    )
    localizacao_gaveta: Mapped[str | None] = mapped_column(String(50))


class AlertaEstoque(Base):
    __tablename__ = "alertas_estoque"

    id_alerta: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("itens_almoxarifado.id_ferramenta", ondelete="CASCADE"),
        nullable=False,
    )
    mensagem_alerta: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        Enum(
            "Pendente",
            "Resolvido",
            name="alerta_estoque_status",
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
        default="Pendente",
        server_default=text("'Pendente'"),
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )


class RegistroQuebra(Base):
    __tablename__ = "registros_quebra"

    id_quebra: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("itens_almoxarifado.id_ferramenta", ondelete="CASCADE"),
        nullable=False,
    )
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="CASCADE"), nullable=False
    )
    descricao_quebra: Mapped[str] = mapped_column(Text, nullable=False)
    foto_url: Mapped[str | None] = mapped_column(String(255))
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
