from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, select

from thaf_api.core.database import Base, SessionLocal, create_db, engine
from thaf_api.models import Perfil


PERFIS_INICIAIS = {
    "coordenador": "Responsável pelo planejamento acadêmico e coordenação de cursos.",
    "gestor": "Responsável pela administração operacional e dos recursos da instituição.",
    "professor": "Responsável pelo ensino prático e validação das ordens de serviço.",
    "aluno": "Estudante responsável por atividades práticas e solicitações de manutenção.",
}


def initialize_database() -> None:
    import thaf_api.models  # noqa: F401

    project_root = Path(__file__).resolve().parents[2]
    config = Config(str(project_root / "alembic.ini"))
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    application_tables = set(Base.metadata.tables)
    has_application_tables = bool(existing_tables & application_tables)
    has_migration_version = "alembic_version" in existing_tables

    if has_application_tables and not has_migration_version:
        for table_name in existing_tables & application_tables:
            actual_columns = {
                column["name"] for column in inspector.get_columns(table_name)
            }
            missing_columns = (
                set(Base.metadata.tables[table_name].columns.keys()) - actual_columns
            )
            if missing_columns:
                raise RuntimeError(
                    f"O banco legado possui colunas ausentes em {table_name}: "
                    f"{', '.join(sorted(missing_columns))}. Faça uma cópia antes "
                    "de ajustar o esquema manualmente."
                )
        create_db()
        command.stamp(config, "head")
    else:
        command.upgrade(config, "head")

    with SessionLocal.begin() as session:
        perfis_existentes = set(session.scalars(select(Perfil.nome_perfil)))
        session.add_all(
            Perfil(nome_perfil=nome, descricao_perfil=descricao)
            for nome, descricao in PERFIS_INICIAIS.items()
            if nome not in perfis_existentes
        )
