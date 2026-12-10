"""Fotos anexadas às solicitações de serviço.

Revision ID: b7f3c1a9d2e4
Revises: 68e4e6d139d2
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql


revision: str = "b7f3c1a9d2e4"
down_revision: Union[str, None] = "68e4e6d139d2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fotos_solicitacao",
        sa.Column("id_foto", sa.Integer(), nullable=False),
        sa.Column("solicitacao_id", sa.Integer(), nullable=False),
        sa.Column("enviado_por_id", sa.Integer(), nullable=True),
        sa.Column("tipo_conteudo", sa.String(length=50), nullable=False),
        sa.Column("tamanho_bytes", sa.Integer(), nullable=False),
        sa.Column(
            "dados",
            sa.LargeBinary().with_variant(mysql.MEDIUMBLOB(), "mysql"),
            nullable=False,
        ),
        sa.Column(
            "criado_em",
            sa.DateTime(),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["solicitacao_id"], ["solicitacoes_servico.id_ss"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["enviado_por_id"], ["usuarios.id_usuario"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id_foto"),
    )
    op.create_index(
        "ix_fotos_solicitacao_solicitacao_id",
        "fotos_solicitacao",
        ["solicitacao_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_fotos_solicitacao_solicitacao_id", table_name="fotos_solicitacao"
    )
    op.drop_table("fotos_solicitacao")
