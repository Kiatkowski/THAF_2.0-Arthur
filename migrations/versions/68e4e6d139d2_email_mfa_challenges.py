"""Persist one-time email MFA challenges.

Revision ID: 68e4e6d139d2
Revises: 3ca542099a27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "68e4e6d139d2"
down_revision: Union[str, None] = "3ca542099a27"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "ix_logs_auditoria_ip_criado",
        "logs_auditoria",
        ["endereco_ip", "criado_em"],
    )
    op.create_table(
        "email_mfa_challenges",
        sa.Column("challenge_id", sa.String(length=64), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("consumed_at", sa.DateTime(), nullable=True),
        sa.Column(
            "criado_em",
            sa.DateTime(),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["usuario_id"], ["usuarios.id_usuario"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("challenge_id"),
    )
    op.create_index(
        "ix_email_mfa_challenges_user_expiry",
        "email_mfa_challenges",
        ["usuario_id", "expires_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_email_mfa_challenges_user_expiry",
        table_name="email_mfa_challenges",
    )
    op.drop_table("email_mfa_challenges")
    op.drop_index("ix_logs_auditoria_ip_criado", table_name="logs_auditoria")
