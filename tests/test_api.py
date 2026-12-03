from datetime import datetime, timezone

import pytest
from sqlalchemy import inspect, select

from database import Base, SessionLocal, engine
from init_db import initialize_database
from models import (
    AlertaEstoque,
    CalendarioPreventivo,
    ItemAlmoxarifado,
    Maquina,
    Perfil,
    Setor,
    SolicitacaoServico,
    TentativaLogin,
)
from tests.conftest import clear_database
from thaf_api.application import validate_production_configuration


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


def test_security_headers_are_sent_for_api_responses(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert response.headers["Permissions-Policy"] == (
        "camera=(), geolocation=(), microphone=()"
    )
    assert response.headers["Cache-Control"] == "no-store"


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


def test_dashboard_aggregates_all_records_instead_of_one_page(client):
    headers = create_coordinator(client)
    user_id = client.get("/api/v1/auth/me", headers=headers).json()["id_usuario"]
    with SessionLocal.begin() as session:
        sector = Setor(nome_setor="Dashboard")
        session.add(sector)
        session.flush()
        item = ItemAlmoxarifado(nome_ferramenta="Chave de teste")
        session.add(item)
        session.flush()

        for index in range(25):
            machine = Maquina(
                setor_id=sector.id_setor,
                tag_maquina=f"D-{index:02}",
                nome_maquina=f"Máquina {index}",
                status_vivo="Parado" if index % 3 == 0 else "Operando",
            )
            session.add(machine)
            session.flush()
            session.add(
                SolicitacaoServico(
                    maquina_id=machine.id_maquina,
                    solicitante_id=user_id,
                    descricao_problema=f"Solicitação {index}",
                    status="Concluída" if index < 5 else "Aberta",
                )
            )
            session.add(
                AlertaEstoque(
                    item_id=item.id_ferramenta,
                    mensagem_alerta=f"Alerta {index}",
                    status="Pendente" if index % 2 == 0 else "Resolvido",
                )
            )
            session.add(
                CalendarioPreventivo(
                    maquina_id=machine.id_maquina,
                    titulo_calendario=f"Preventiva {index}",
                    frequencia_calendario="Mensal",
                    data_proxima_execucao=datetime(2026, 12, 31).date(),
                    status="Agendada" if index < 7 else "Concluída",
                )
            )

    response = client.get("/api/v1/dashboard", headers=headers)
    assert response.status_code == 200
    summary = response.json()
    assert summary["machine_count"] == 25
    assert summary["request_count"] == 25
    assert summary["open_request_count"] == 20
    assert summary["request_status_counts"]["Concluída"] == 5
    assert summary["request_status_counts"]["Aberta"] == 20
    assert summary["machine_status_counts"]["Parado"] == 9
    assert summary["machine_status_counts"]["Operando"] == 16
    assert summary["pending_alert_count"] == 13
    assert summary["active_preventive_count"] == 7
    assert len(summary["recent_requests"]) == 5
    assert summary["recent_requests"][0]["id_ss"] > summary["recent_requests"][-1]["id_ss"]


def test_production_configuration_requires_secure_explicit_settings(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "")
    monkeypatch.setenv(
        "DATABASE_URL",
        f"postgresql+psycopg://user:{'p' * 32}@db/thaf",
    )
    monkeypatch.setenv("ALLOWED_HOSTS", "thaf.example.com")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        validate_production_configuration()

    monkeypatch.setenv("JWT_SECRET_KEY", "a" * 48)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user:pass@db/thaf")
    with pytest.raises(RuntimeError, match="senha do PostgreSQL"):
        validate_production_configuration()
    monkeypatch.setenv(
        "DATABASE_URL",
        f"postgresql+psycopg://user:{'p' * 32}@db/thaf",
    )
    monkeypatch.setenv("ALLOWED_HOSTS", "*")
    with pytest.raises(RuntimeError, match="ALLOWED_HOSTS"):
        validate_production_configuration()

    monkeypatch.setenv("ALLOWED_HOSTS", "thaf.example.com")
    monkeypatch.setenv("CORS_ORIGINS", "http://other.example.com")
    with pytest.raises(RuntimeError, match="HTTPS"):
        validate_production_configuration()

    monkeypatch.setenv("CORS_ORIGINS", "")
    assert validate_production_configuration() == ["thaf.example.com"]


def test_student_dashboard_only_counts_their_own_requests(client):
    coordinator_headers = create_coordinator(client)
    coordinator_id = client.get(
        "/api/v1/auth/me", headers=coordinator_headers
    ).json()["id_usuario"]
    student_response = client.post(
        "/api/v1/auth/register",
        json={
            "nome_usuario": "Aluno do Painel",
            "email_usuario": "aluno-painel@example.com",
            "senha": "senha-segura-de-teste",
        },
    )
    assert student_response.status_code == 201
    student_headers = {
        "Authorization": f"Bearer {student_response.json()['access_token']}"
    }

    with SessionLocal.begin() as session:
        sector = Setor(nome_setor="Privacidade do painel")
        session.add(sector)
        session.flush()
        machine = Maquina(
            setor_id=sector.id_setor,
            tag_maquina="PRIV-01",
            nome_maquina="Máquina privada",
        )
        session.add(machine)
        session.flush()
        session.add(
            SolicitacaoServico(
                maquina_id=machine.id_maquina,
                solicitante_id=coordinator_id,
                descricao_problema="Solicitação de outro usuário",
            )
        )

    response = client.get("/api/v1/dashboard", headers=student_headers)
    assert response.status_code == 200
    summary = response.json()
    assert summary["machine_count"] == 1
    assert summary["request_count"] == 0
    assert summary["recent_requests"] == []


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
