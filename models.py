from datetime import date, datetime, time

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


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


class EmailMfaChallenge(Base):
    __tablename__ = "email_mfa_challenges"
    __table_args__ = (
        Index("ix_email_mfa_challenges_user_expiry", "usuario_id", "expires_at"),
    )

    challenge_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    usuario_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id_usuario", ondelete="CASCADE"), nullable=False
    )
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
