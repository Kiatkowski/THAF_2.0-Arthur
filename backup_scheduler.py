import argparse
import logging
import math
import os
import sqlite3
import time
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from backup_db import create_backup


logger = logging.getLogger("thaf.backup_scheduler")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Executa e verifica backups do THAF em intervalos regulares."
    )
    parser.add_argument(
        "--interval-hours",
        type=float,
        default=float(os.getenv("BACKUP_INTERVAL_HOURS", "6")),
        help="Intervalo entre backups em horas (padrão: 6).",
    )
    parser.add_argument(
        "--retention-days",
        type=int,
        default=int(os.getenv("BACKUP_RETENTION_DAYS", "30")),
        help="Dias para manter backups verificados (padrão: 30).",
    )
    parser.add_argument(
        "--directory",
        default=os.getenv("BACKUP_DIR", "backups"),
        help="Diretório persistente de destino.",
    )
    arguments = parser.parse_args()
    if not math.isfinite(arguments.interval_hours) or arguments.interval_hours <= 0:
        parser.error("--interval-hours deve ser um número finito maior que zero.")
    if arguments.retention_days < 1:
        parser.error("--retention-days deve ser pelo menos um.")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    database_url = os.getenv("DATABASE_URL", "sqlite:///./thaf.db")
    backup_directory = Path(arguments.directory).expanduser().resolve()
    interval_seconds = arguments.interval_hours * 60 * 60

    while True:
        try:
            backup = create_backup(
                database_url,
                backup_directory,
                arguments.retention_days,
            )
        except (OSError, RuntimeError, ValueError, sqlite3.Error, SQLAlchemyError):
            logger.exception("Falha ao criar ou verificar o backup.")
        else:
            logger.info("Backup criado e verificado: %s", backup)
        time.sleep(interval_seconds)


if __name__ == "__main__":
    main()
