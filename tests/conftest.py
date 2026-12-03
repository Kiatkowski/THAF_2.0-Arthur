import os
import tempfile
from pathlib import Path

import pytest


TEST_DATABASE = Path(tempfile.gettempdir()) / f"thaf-tests-{os.getpid()}.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DATABASE.as_posix()}"
os.environ["JWT_SECRET_KEY"] = "tests-only-secret-key-with-at-least-32-characters"
os.environ["BOOTSTRAP_TOKEN"] = "tests-bootstrap-token"

from database import Base, engine
from main import app
from sqlalchemy import inspect, text
from starlette.testclient import TestClient


def clear_database():
    Base.metadata.drop_all(bind=engine)
    if "alembic_version" in inspect(engine).get_table_names():
        with engine.begin() as connection:
            connection.execute(text("DROP TABLE alembic_version"))


@pytest.fixture
def client():
    clear_database()
    with TestClient(app) as test_client:
        yield test_client
    clear_database()


@pytest.fixture(scope="session", autouse=True)
def remove_test_database():
    yield
    engine.dispose()
    TEST_DATABASE.unlink(missing_ok=True)
