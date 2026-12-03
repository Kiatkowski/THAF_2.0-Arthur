import argparse
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.engine import make_url


BACKUP_PATTERN = re.compile(r"^thaf_backup_\d{8}T\d{12}Z\.(?:sqlite|dump)$")


def _backup_sqlite(database_path: str, temporary_path: Path) -> None:
    if not database_path or database_path == ":memory:":
        raise ValueError("O backup precisa apontar para um arquivo SQLite persistente.")
    source_path = Path(database_path).expanduser().resolve()
    if not source_path.is_file():
        raise FileNotFoundError(f"Arquivo de banco SQLite não encontrado: {source_path}")
    with closing(sqlite3.connect(str(source_path))) as source:
        with closing(sqlite3.connect(str(temporary_path))) as destination:
            source.backup(destination)


def _backup_postgresql(url, temporary_path: Path) -> None:
    executable = shutil.which("pg_dump")
    if executable is None:
        raise RuntimeError("pg_dump não foi encontrado; instale as ferramentas do PostgreSQL.")

    arguments = [executable, "--format=custom", "--file", str(temporary_path)]
    if url.host:
        arguments.extend(["--host", url.host])
    if url.port:
        arguments.extend(["--port", str(url.port)])
    if url.username:
        arguments.extend(["--username", url.username])
    if not url.database:
        raise ValueError("DATABASE_URL do PostgreSQL não informa o banco de dados.")
    arguments.append(url.database)

    environment = os.environ.copy()
    if url.password:
        environment["PGPASSWORD"] = url.password
    sslmode = url.query.get("sslmode")
    if sslmode:
        environment["PGSSLMODE"] = str(sslmode)
    try:
        subprocess.run(
            arguments,
            check=True,
            capture_output=True,
            text=True,
            env=environment,
        )
    except subprocess.CalledProcessError as error:
        message = error.stderr.strip() or "pg_dump retornou um erro sem detalhes."
        raise RuntimeError(f"Falha ao criar backup PostgreSQL: {message}") from error


def _verify_sqlite_backup(backup_path: Path) -> None:
    with closing(sqlite3.connect(str(backup_path))) as backup:
        integrity = backup.execute("PRAGMA integrity_check").fetchone()
        if integrity != ("ok",):
            raise RuntimeError(f"Backup SQLite inválido: {integrity}")
        source_tables = [
            row[0]
            for row in backup.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        if not source_tables:
            raise RuntimeError("Backup SQLite não contém tabelas.")
        with tempfile.TemporaryDirectory(prefix="thaf-restore-test-") as directory:
            restored_path = Path(directory) / "restored.sqlite"
            with closing(sqlite3.connect(str(restored_path))) as restored:
                backup.backup(restored)
            with closing(sqlite3.connect(str(restored_path))) as restored:
                restored_integrity = restored.execute(
                    "PRAGMA integrity_check"
                ).fetchone()
                if restored_integrity != ("ok",):
                    raise RuntimeError(
                        f"Restauração de teste SQLite inválida: {restored_integrity}"
                    )
                restored_tables = [
                    row[0]
                    for row in restored.execute(
                        "SELECT name FROM sqlite_master "
                        "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                    )
                ]
                if restored_tables != source_tables:
                    raise RuntimeError(
                        "A restauração de teste não reproduziu as tabelas do backup."
                    )
                for table in source_tables:
                    quoted_table = table.replace('"', '""')
                    backup_count = backup.execute(
                        f'SELECT COUNT(*) FROM "{quoted_table}"'
                    ).fetchone()
                    restored_count = restored.execute(
                        f'SELECT COUNT(*) FROM "{quoted_table}"'
                    ).fetchone()
                    if backup_count != restored_count:
                        raise RuntimeError(
                            f"A restauração de teste divergiu na tabela {table}."
                        )


def _verify_postgresql_backup(backup_path: Path) -> None:
    executable = shutil.which("pg_restore")
    if executable is None:
        raise RuntimeError(
            "pg_restore não foi encontrado; instale as ferramentas do PostgreSQL."
        )
    try:
        subprocess.run(
            [executable, "--list", str(backup_path)],
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as error:
        message = error.stderr.strip() or "pg_restore retornou um erro sem detalhes."
        raise RuntimeError(f"Backup PostgreSQL inválido: {message}") from error


def verify_backup(backup_path: Path, backend: str | None = None) -> None:
    if not backup_path.is_file():
        raise FileNotFoundError(f"Arquivo de backup não encontrado: {backup_path}")
    selected_backend = backend or {
        ".sqlite": "sqlite",
        ".dump": "postgresql",
    }.get(backup_path.suffix.lower())
    if selected_backend == "sqlite":
        _verify_sqlite_backup(backup_path)
    elif selected_backend == "postgresql":
        _verify_postgresql_backup(backup_path)
    else:
        raise ValueError("Não foi possível identificar o formato do backup.")


def prune_backups(backup_directory: Path, retention_days: int) -> list[Path]:
    cutoff = datetime.now(timezone.utc).timestamp() - timedelta(
        days=retention_days
    ).total_seconds()
    removed = []
    for candidate in backup_directory.iterdir():
        if (
            candidate.is_file()
            and BACKUP_PATTERN.fullmatch(candidate.name)
            and candidate.stat().st_mtime < cutoff
        ):
            candidate.unlink()
            removed.append(candidate)
    return removed


def create_backup(
    database_url: str,
    backup_directory: Path,
    retention_days: int,
) -> Path:
    if retention_days < 1:
        raise ValueError("A retenção deve ser de pelo menos um dia.")
    url = make_url(database_url)
    if url.get_backend_name() not in {"sqlite", "postgresql"}:
        raise ValueError("O backup automático suporta somente SQLite e PostgreSQL.")

    backup_directory.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    extension = "sqlite" if url.get_backend_name() == "sqlite" else "dump"
    backup_path = backup_directory / f"thaf_backup_{timestamp}.{extension}"
    handle = tempfile.NamedTemporaryFile(
        prefix=".thaf_backup_",
        suffix=".tmp",
        dir=backup_directory,
        delete=False,
    )
    temporary_path = Path(handle.name)
    handle.close()
    try:
        if url.get_backend_name() == "sqlite":
            _backup_sqlite(url.database or "", temporary_path)
        else:
            _backup_postgresql(url, temporary_path)
        verify_backup(temporary_path, url.get_backend_name())
        temporary_path.replace(backup_path)
    finally:
        temporary_path.unlink(missing_ok=True)

    prune_backups(backup_directory, retention_days)
    return backup_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Cria e mantém backups do banco THAF.")
    parser.add_argument(
        "--directory",
        default=os.getenv("BACKUP_DIR", "backups"),
        help="Diretório de destino (padrão: BACKUP_DIR ou ./backups).",
    )
    parser.add_argument(
        "--retention-days",
        type=int,
        default=int(os.getenv("BACKUP_RETENTION_DAYS", "30")),
        help="Dias para manter backups gerados por este script (padrão: 30).",
    )
    parser.add_argument(
        "--verify-existing",
        type=Path,
        help="Testa a integridade e restauração isolada de um backup existente.",
    )
    arguments = parser.parse_args()
    if arguments.verify_existing:
        backup_path = arguments.verify_existing.expanduser().resolve()
        verify_backup(backup_path)
        print(f"Backup verificado e restaurado em ambiente temporário: {backup_path}")
        return
    database_url = os.getenv("DATABASE_URL", "sqlite:///./thaf.db")
    backup_path = create_backup(
        database_url,
        Path(arguments.directory).expanduser().resolve(),
        arguments.retention_days,
    )
    print(f"Backup criado: {backup_path}")


if __name__ == "__main__":
    main()
