from datetime import datetime, timezone

from sqlalchemy import inspect, select

from database import Base, SessionLocal, engine
from init_db import initialize_database
from models import Perfil, TentativaLogin
from tests.conftest import clear_database


def create_coordinator(client):
    response = client.post(
        "/api/v1/auth/bootstrap",
        json={
            "token": "tests-bootstrap-token",
            "nome_usuario": "Coordenadora de Teste",
            "email_usuario": "coordenadora@example.com",
            "senha": "senha-segura-de-teste",
        },
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_fresh_database_is_migrated_and_seeded(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert "alembic_version" in inspect(engine).get_table_names()
    assert client.get("/api/v1").status_code == 200


def test_legacy_database_is_stamped_without_losing_existing_rows(client):
    clear_database()
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE tentativas_login")
    with SessionLocal.begin() as session:
        session.add(Perfil(nome_perfil="coordenador", descricao_perfil="mantido"))

    initialize_database()

    with SessionLocal() as session:
        profile = session.scalar(
            select(Perfil).where(Perfil.nome_perfil == "coordenador")
        )
        assert profile is not None
        assert profile.descricao_perfil == "mantido"
    assert "alembic_version" in inspect(engine).get_table_names()
    assert "tentativas_login" in inspect(engine).get_table_names()


def test_resource_filters_status_profiles_and_dates(client):
    headers = create_coordinator(client)
    sector_response = client.post(
        "/api/v1/setores",
        headers=headers,
        json={"nome_setor": "Usinagem"},
    )
    assert sector_response.status_code == 201
    sector_id = sector_response.json()["id_setor"]
    for tag, status in (("M-01", "Operando"), ("M-02", "Parado")):
        response = client.post(
            "/api/v1/maquinas",
            headers=headers,
            json={
                "setor_id": sector_id,
                "tag_maquina": tag,
                "nome_maquina": f"Máquina {tag}",
                "status_vivo": status,
            },
        )
        assert response.status_code == 201

    today = datetime.now(timezone.utc).date().isoformat()
    response = client.get(
        f"/api/v1/maquinas?status=Parado&date_from={today}&date_to={today}",
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["tag_maquina"] == "M-02"

    profiles = client.get("/api/v1/perfis", headers=headers).json()["items"]
    student_profile = next(
        profile for profile in profiles if profile["nome_perfil"] == "aluno"
    )
    user_response = client.post(
        "/api/v1/usuarios",
        headers=headers,
        json={
            "nome_usuario": "Aluno de Teste",
            "email_usuario": "aluno@example.com",
            "senha": "senha-segura-de-teste",
            "perfil_id": student_profile["id_perfil"],
        },
    )
    assert user_response.status_code == 201
    filtered_users = client.get(
        f"/api/v1/usuarios?profile_id={student_profile['id_perfil']}&date_from={today}",
        headers=headers,
    )
    assert filtered_users.status_code == 200
    assert filtered_users.json()["total"] == 1
    assert filtered_users.json()["items"][0]["nome_usuario"] == "Aluno de Teste"


def test_login_failures_are_audited_and_rate_limited(client):
    headers = create_coordinator(client)
    for _ in range(5):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "nao-existe@example.com", "senha": "senha-errada"},
        )
        assert response.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "nao-existe@example.com", "senha": "senha-errada"},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0

    attempts = client.get("/api/v1/tentativas_login", headers=headers)
    assert attempts.status_code == 200
    assert attempts.json()["total"] == 6
    assert all(not attempt["sucesso"] for attempt in attempts.json()["items"])
    assert all("email_hash" not in attempt for attempt in attempts.json()["items"])


def test_successful_login_is_recorded(client):
    headers = create_coordinator(client)
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "coordenadora@example.com",
            "senha": "senha-segura-de-teste",
        },
    )
    assert response.status_code == 200
    attempts = client.get("/api/v1/tentativas_login", headers=headers)
    assert attempts.status_code == 200
    assert attempts.json()["total"] == 1
    assert attempts.json()["items"][0]["sucesso"] is True


def test_students_can_only_view_their_own_requests(client):
    create_coordinator(client)
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "nome_usuario": "Aluno",
            "email_usuario": "aluno@example.com",
            "senha": "senha-segura-de-teste",
        },
    )
    assert registration.status_code == 201
    student_headers = {
        "Authorization": f"Bearer {registration.json()['access_token']}"
    }
    attempt_rows = client.get("/api/v1/tentativas_login", headers=student_headers)
    assert attempt_rows.status_code == 403
