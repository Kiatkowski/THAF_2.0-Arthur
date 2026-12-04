import argparse
import logging
import math
import os
import sqlite3
import time
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from scripts.backup_db import create_backup


logger = logging.getLogger("thaf.backup_scheduler")


def upload_backup_to_s3(backup: Path) -> bool:
    bucket = os.getenv("BACKUP_S3_BUCKET", "").strip()
    if not bucket:
        return False
    endpoint = os.getenv("BACKUP_S3_ENDPOINT_URL", "").strip() or None
    if endpoint and not endpoint.startswith("https://"):
        raise ValueError("O endpoint S3 precisa usar HTTPS.")

    import boto3
    from botocore.exceptions import BotoCoreError, ClientError

    prefix = os.getenv("BACKUP_S3_PREFIX", "thaf").strip("/")
    key = f"{prefix}/{backup.name}" if prefix else backup.name
    try:
        client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name=os.getenv("BACKUP_S3_REGION") or None,
        )
        client.upload_file(
            str(backup),
            bucket,
            key,
            ExtraArgs={"ServerSideEncryption": "AES256"},
        )
    except (BotoCoreError, ClientError) as error:
        raise RuntimeError(f"Falha ao enviar backup criptografado ao S3: {error}") from error
    return True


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
            try:
                if upload_backup_to_s3(backup):
                    logger.info("Backup enviado ao bucket S3 configurado.")
                else:
                    logger.info(
                        "Upload externo não configurado; backup mantido no volume local."
                    )
            except (OSError, RuntimeError, ValueError):
                logger.exception(
                    "Falha no upload externo; backup verificado permanece no volume local."
                )
        time.sleep(interval_seconds)


if __name__ == "__main__":
    main()
