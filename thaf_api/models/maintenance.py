from datetime import date, datetime, time

from sqlalchemy import (
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    Time,
    func,
    text,
)
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import Mapped, mapped_column

from thaf_api.core.database import Base


class SolicitacaoServico(Base):
    __tablename__ = "solicitacoes_servico"

    id_ss: Mapped[int] = mapped_column(primary_key=True)
    maquina_id: Mapped[int] = mapped_column(
        ForeignKey("maquinas.id_maquina", ondelete="CASCADE"), nullable=False
    )
    solicitante_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="CASCADE"), nullable=False
    )
    responsavel_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="SET NULL")
    )
    professor_validador_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="SET NULL")
    )
    descricao_problema: Mapped[str] = mapped_column(Text, nullable=False)
    prioridade_ss: Mapped[str] = mapped_column(
        Enum(
            "Baixa",
            "Média",
            "Alta",
            name="solicitacao_prioridade",
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
        default="Média",
        server_default=text("'Média'"),
    )
    tipo_manutencao: Mapped[str] = mapped_column(
        Enum(
            "Corretiva",
            "Preventiva",
            "Preditiva",
            name="tipo_manutencao_solicitacao",
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
        default="Corretiva",
        server_default=text("'Corretiva'"),
    )
    status: Mapped[str] = mapped_column(
        Enum(
            "Aberta",
            "Em Análise",
            "Aguardando Peças",
            "Execução",
            "Validação",
            "Concluída",
            name="solicitacao_servico_status",
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
        default="Aberta",
        server_default=text("'Aberta'"),
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )


class FotoSolicitacao(Base):
    """Foto anexada a uma solicitação de serviço.

    A imagem fica guardada no próprio banco para não se perder quando o
    container do Railway é recriado (o disco dele é temporário).
    """

    __tablename__ = "fotos_solicitacao"

    id_foto: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(
        ForeignKey("solicitacoes_servico.id_ss", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    enviado_por_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="SET NULL")
    )
    tipo_conteudo: Mapped[str] = mapped_column(String(50), nullable=False)
    tamanho_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    dados: Mapped[bytes] = mapped_column(
        LargeBinary().with_variant(mysql.MEDIUMBLOB(), "mysql"),
        nullable=False,
        deferred=True,
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )


class OrdemServico(Base):
    __tablename__ = "ordens_servico"

    id_os: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(
        ForeignKey("solicitacoes_servico.id_ss", ondelete="CASCADE"), nullable=False
    )
    maquina_id: Mapped[int] = mapped_column(
        ForeignKey("maquinas.id_maquina", ondelete="CASCADE"), nullable=False
    )
    turma_id: Mapped[int | None] = mapped_column(
        ForeignKey("turmas.id_turma", ondelete="SET NULL")
    )
    tipo_manutencao: Mapped[str] = mapped_column(
        Enum(
            "Corretiva",
            "Preventiva",
            "Preditiva",
            "Melhoria",
            name="tipo_manutencao_os",
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
    )
    criticidade_os: Mapped[str] = mapped_column(
        Enum(
            "Baixa",
            "Média",
            "Alta",
            "Crítica",
            name="ordem_servico_criticidade",
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
    )
    descricao_execucao: Mapped[str] = mapped_column(Text, nullable=False)
    pecas_usadas: Mapped[str | None] = mapped_column(Text)
    data_execucao: Mapped[date] = mapped_column(Date, nullable=False)
    hora_inicio: Mapped[time] = mapped_column(Time, nullable=False)
    hora_fim: Mapped[time] = mapped_column(Time, nullable=False)
    quantidade_pessoas: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )


class SolicitacaoCompra(Base):
    __tablename__ = "solicitacoes_compras"

    id_solicitacao: Mapped[int] = mapped_column(primary_key=True)
    solicitante_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="CASCADE"), nullable=False
    )
    professor_responsavel_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="RESTRICT"), nullable=False
    )
    turma_id: Mapped[int | None] = mapped_column(
        ForeignKey("turmas.id_turma", ondelete="SET NULL")
    )
    maquina_id: Mapped[int | None] = mapped_column(
        ForeignKey("maquinas.id_maquina", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(
        Enum(
            "Não Visualizado",
            "Em Análise",
            "Pedido em Andamento",
            "Entregue",
            name="solicitacao_compra_status",
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
        default="Não Visualizado",
        server_default=text("'Não Visualizado'"),
    )
    especificacao_tecnica: Mapped[str] = mapped_column(Text, nullable=False)
    quantidade_solicitacao: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    sap_solicitacao: Mapped[str | None] = mapped_column(String(50))
    justificativa_solicitacao: Mapped[str] = mapped_column(Text, nullable=False)
    patrimonio: Mapped[str | None] = mapped_column(String(50))
    equipamento: Mapped[str | None] = mapped_column(String(100))
    conjunto_mecanico: Mapped[str | None] = mapped_column(String(100))
    arquivos: Mapped[str | None] = mapped_column(String(255))
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )


class CalendarioPreventivo(Base):
    __tablename__ = "calendario_preventivo"

    id_calendario: Mapped[int] = mapped_column(primary_key=True)
    maquina_id: Mapped[int] = mapped_column(
        ForeignKey("maquinas.id_maquina", ondelete="CASCADE"), nullable=False
    )
    turma_id: Mapped[int | None] = mapped_column(
        ForeignKey("turmas.id_turma", ondelete="SET NULL")
    )
    responsavel_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="SET NULL")
    )
    titulo_calendario: Mapped[str] = mapped_column(String(100), nullable=False)
    descricao_calendario: Mapped[str | None] = mapped_column(Text)
    frequencia_calendario: Mapped[str] = mapped_column(
        Enum(
            "Diária",
            "Semanal",
            "Quinzenal",
            "Mensal",
            "Semestral",
            "Anual",
            name="calendario_frequencia",
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
    )
    data_proxima_execucao: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(
        Enum(
            "Agendada",
            "Em Execução",
            "Concluída",
            "Atrasada",
            "Cancelada",
            name="calendario_status",
            native_enum=False,
            create_constraint=True,
        ),
        nullable=False,
        default="Agendada",
        server_default=text("'Agendada'"),
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
