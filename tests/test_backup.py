import os
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from backup_db import create_backup, verify_backup


def test_sqlite_backup_is_readable_and_prunes_only_old_generated_files(tmp_path):
    source = tmp_path / "source.sqlite"
    with sqlite3.connect(source) as connection:
        connection.execute("CREATE TABLE sample (value TEXT NOT NULL)")
        connection.execute("INSERT INTO sample (value) VALUES ('preserved')")

    backup_directory = tmp_path / "backups"
    backup_directory.mkdir()
    expired = backup_directory / "thaf_backup_20000101T000000000000Z.sqlite"
    expired.write_text("expired", encoding="utf-8")
    expired_timestamp = (
        datetime.now(timezone.utc) - timedelta(days=40)
    ).timestamp()
    os.utime(expired, (expired_timestamp, expired_timestamp))
    unrelated = backup_directory / "keep-me.txt"
    unrelated.write_text("keep", encoding="utf-8")

    backup = create_backup(
        f"sqlite:///{source.as_posix()}",
        backup_directory,
        retention_days=30,
    )

    assert backup.is_file()
    with sqlite3.connect(backup) as connection:
        assert connection.execute("SELECT value FROM sample").fetchone()[0] == "preserved"
    assert not expired.exists()
    assert unrelated.exists()
    verify_backup(backup)


def test_backup_verification_rejects_corrupted_sqlite_file(tmp_path):
    corrupted = tmp_path / "corrupted.sqlite"
    corrupted.write_bytes(b"not a SQLite database")

    with pytest.raises(sqlite3.DatabaseError):
        verify_backup(corrupted)
