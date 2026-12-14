from datetime import datetime, timedelta, timezone

import bcrypt
import pytest
from sqlalchemy import inspect, select

from thaf_api.core.database import Base, SessionLocal, engine
from thaf_api.core.initialization import initialize_database
from thaf_api.models import (
    AlertaEstoque,
    CalendarioPreventivo,
    EmailMfaChallenge,
    ItemAlmoxarifado,
    Maquina,
    Perfil,
    Setor,
    SolicitacaoServico,
    TentativaLogin,
    Usuario,
)
from tests.conftest import clear_database
from thaf_api.application import validate_production_configuration
from thaf_api.security import verify_password
import thaf_api.auth as auth_module


def create_coordinator(client):
    bootstrap_token = auth_module._bootstrap_token
    assert bootstrap_token is not None
    response = client.post(
        "/api/v1/auth/bootstrap",
        json={
            "token": bootstrap_token,
            "nome_usuario": "Coordenadora de Teste",
            "email_usuario": "coordenadora@example.com",
            "senha": "senha-segura-de-teste",
        },
    )
    assert response.status_code == 200
    assert auth_module._bootstrap_token is None
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_bootstrap_status_hides_first_coordinator_setup_once_created(client):
    status = client.get("/api/v1/auth/bootstrap/status")
    assert status.status_code == 200
    assert status.json() == {"disponivel": True}

    create_coordinator(client)

    assert client.get("/api/v1/auth/bootstrap/status").json() == {"disponivel": False}


def test_bootstrap_rejects_an_invalid_generated_token(client):
    response = client.post(
        "/api/v1/auth/bootstrap",
        json={
            "token": "invalid-token",
            "nome_usuario": "Coordenadora de Teste",
            "email_usuario": "coordenadora@example.com",
            "senha": "senha-segura-de-teste",
        },
    )
    assert response.status_code == 403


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
        "camera=(self), geolocation=(), microphone=()"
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
    latest_maintenance = response.json()["items"][0]["ultima_manutencao"]
    assert latest_maintenance
    datetime.fromisoformat(latest_maintenance)

    profiles = client.get("/api/v1/perfis", headers=headers).json()["items"]
    student_profile = next(
        profile for profile in profiles if profile["nome_perfil"] == "aluno"
    )
    user_response = client.post(
        "/api/v1/usuarios",
        headers=headers,
        json={
            "nome_usuario": "Aluno de Teste",
            "email_usuario": "aluno@estudante.sesisenai.org.br",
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


def test_student_email_domain_and_teacher_options(client):
    headers = create_coordinator(client)
    profiles = client.get("/api/v1/perfis", headers=headers).json()["items"]
    profile_ids = {profile["nome_perfil"]: profile["id_perfil"] for profile in profiles}

    invalid_registration = client.post(
        "/api/v1/auth/register",
        json={
            "nome_usuario": "Aluno sem domínio SENAI",
            "email_usuario": "aluno@example.com",
            "senha": "senha-segura-de-teste",
        },
    )
    assert invalid_registration.status_code == 422
    assert "Apenas perfis do SENAI podem acessar" in str(invalid_registration.json())

    invalid_student = client.post(
        "/api/v1/usuarios",
        headers=headers,
        json={
            "nome_usuario": "Aluno inválido",
            "email_usuario": "aluno-admin@example.com",
            "senha": "senha-segura-de-teste",
            "perfil_id": profile_ids["aluno"],
        },
    )
    assert invalid_student.status_code == 422

    professor = client.post(
        "/api/v1/usuarios",
        headers=headers,
        json={
            "nome_usuario": "Professora de Teste",
            "email_usuario": "professora@example.com",
            "senha": "senha-segura-de-teste",
            "perfil_id": profile_ids["professor"],
        },
    )
    assert professor.status_code == 201

    registration = client.post(
        "/api/v1/auth/register",
        json={
            "nome_usuario": "Aluno autorizado",
            "email_usuario": "aluno@estudante.sesisenai.org.br",
            "senha": "senha-segura-de-teste",
        },
    )
    assert registration.status_code == 201
    student_headers = {
        "Authorization": f"Bearer {registration.json()['access_token']}"
    }

    teacher_options = client.get("/api/v1/professores", headers=student_headers)
    assert teacher_options.status_code == 200
    assert teacher_options.json()["items"] == [
        {
            "id_usuario": professor.json()["id_usuario"],
            "nome_usuario": "Professora de Teste",
        }
    ]
    assert client.get("/api/v1/usuarios", headers=student_headers).status_code == 403

    role_change = client.patch(
        f"/api/v1/usuarios/{professor.json()['id_usuario']}",
        headers=headers,
        json={"perfil_id": profile_ids["aluno"]},
    )
    assert role_change.status_code == 422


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
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_FROM", "thaf@example.com")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        validate_production_configuration()

    monkeypatch.setenv("JWT_SECRET_KEY", "a" * 48)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user:pass@db/thaf")
    with pytest.raises(RuntimeError, match="senha do banco"):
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


def test_production_configuration_accepts_aiven_mysql_with_tls(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "a" * 48)
    monkeypatch.setenv(
        "DATABASE_URL",
        f"mysql://avnadmin:{'p' * 40}@mysql.example.com:15574/defaultdb"
        "?ssl-mode=REQUIRED",
    )
    monkeypatch.setenv("ALLOWED_HOSTS", "thaf.example.com")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_FROM", "thaf@example.com")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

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
            "email_usuario": "aluno-painel@estudante.sesisenai.org.br",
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


def test_production_admin_login_requires_single_use_email_code(client, monkeypatch):
    create_coordinator(client)
    monkeypatch.setenv("APP_ENV", "production")
    sent_codes = []
    monkeypatch.setattr(
        auth_module,
        "send_login_code",
        lambda recipient, code: sent_codes.append((recipient, code)),
    )

    login_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "coordenadora@example.com",
            "senha": "senha-segura-de-teste",
        },
    )
    assert login_response.status_code == 200
    challenge = login_response.json()
    assert challenge["mfa_required"] is True
    assert "access_token" not in challenge
    assert sent_codes[0][0] == "coordenadora@example.com"

    with SessionLocal() as session:
        stored_challenge = session.get(EmailMfaChallenge, challenge["challenge_id"])
        stored_challenge.criado_em = datetime.now(timezone.utc).replace(
            tzinfo=None
        ) - timedelta(minutes=2)
        session.commit()

    resend_response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "coordenadora@example.com",
            "senha": "senha-segura-de-teste",
        },
    )
    assert resend_response.status_code == 200
    resent_challenge = resend_response.json()

    old_code_response = client.post(
        "/api/v1/auth/mfa/verify",
        json={"challenge_id": challenge["challenge_id"], "code": sent_codes[0][1]},
    )
    assert old_code_response.status_code == 401

    verify_response = client.post(
        "/api/v1/auth/mfa/verify",
        json={
            "challenge_id": resent_challenge["challenge_id"],
            "code": sent_codes[1][1],
        },
    )
    assert verify_response.status_code == 200
    assert verify_response.json()["access_token"]
    repeated_response = client.post(
        "/api/v1/auth/mfa/verify",
        json={
            "challenge_id": resent_challenge["challenge_id"],
            "code": sent_codes[1][1],
        },
    )
    assert repeated_response.status_code == 401


def test_production_bootstrap_also_requires_email_mfa(client, monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    sent_codes = []
    bootstrap_token = auth_module._bootstrap_token
    assert bootstrap_token is not None
    monkeypatch.setattr(
        auth_module,
        "send_login_code",
        lambda recipient, code: sent_codes.append((recipient, code)),
    )

    response = client.post(
        "/api/v1/auth/bootstrap",
        json={
            "token": bootstrap_token,
            "nome_usuario": "Coordenadora Inicial",
            "email_usuario": "inicial@example.com",
            "senha": "senha-segura-de-teste",
        },
    )
    assert response.status_code == 200
    assert response.json()["mfa_required"] is True
    assert "access_token" not in response.json()
    assert sent_codes[0][0] == "inicial@example.com"


def test_public_registration_is_limited_per_ip(client):
    for index in range(20):
        response = client.post(
            "/api/v1/auth/register",
            json={
                "nome_usuario": f"Aluno {index}",
                "email_usuario": f"aluno-{index}@estudante.sesisenai.org.br",
                "senha": "senha-segura-de-teste",
            },
        )
        assert response.status_code == 201

    limited = client.post(
        "/api/v1/auth/register",
        json={
            "nome_usuario": "Aluno extra",
            "email_usuario": "aluno-extra@estudante.sesisenai.org.br",
            "senha": "senha-segura-de-teste",
        },
    )
    assert limited.status_code == 429
    assert 1 <= int(limited.headers["Retry-After"]) <= 3600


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


def test_bcrypt_login_rehashes_password_to_scrypt(client):
    password = "senha-legada-segura"
    bcrypt_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(rounds=4),
    ).replace(b"$2b$", b"$2a$", 1).decode("ascii")
    assert bcrypt_hash.startswith("$2a$")
    with SessionLocal.begin() as session:
        coordinator_profile_id = session.scalar(
            select(Perfil.id_perfil).where(Perfil.nome_perfil == "coordenador")
        )
        user = Usuario(
            perfil_id=coordinator_profile_id,
            nome_usuario="Coordenador legado",
            email_usuario="coordenador-legado@example.com",
            senha_hash=bcrypt_hash,
        )
        session.add(user)
        session.flush()
        user_id = user.id_usuario

    failed_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "coordenador-legado@example.com",
            "senha": "senha-incorreta",
        },
    )
    assert failed_login.status_code == 401
    with SessionLocal() as session:
        assert session.get(Usuario, user_id).senha_hash == bcrypt_hash

    successful_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "coordenador-legado@example.com",
            "senha": password,
        },
    )
    assert successful_login.status_code == 200
    with SessionLocal() as session:
        upgraded_hash = session.get(Usuario, user_id).senha_hash
    assert upgraded_hash.startswith("scrypt$")
    assert verify_password(password, upgraded_hash)


def test_students_can_only_view_their_own_requests(client):
    create_coordinator(client)
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "nome_usuario": "Aluno",
            "email_usuario": "aluno@estudante.sesisenai.org.br",
            "senha": "senha-segura-de-teste",
        },
    )
    assert registration.status_code == 201
    student_headers = {
        "Authorization": f"Bearer {registration.json()['access_token']}"
    }
    attempt_rows = client.get("/api/v1/tentativas_login", headers=student_headers)
    assert attempt_rows.status_code == 403


def test_production_configuration_accepts_railway_defaults(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "a" * 48)
    monkeypatch.setenv(
        "DATABASE_URL",
        f"postgres://user:{'p' * 32}@postgres.railway.internal:5432/railway",
    )
    monkeypatch.delenv("ALLOWED_HOSTS", raising=False)
    monkeypatch.setenv("RAILWAY_PUBLIC_DOMAIN", "thaf.up.railway.app")
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_FROM", "thaf@example.com")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    assert validate_production_configuration() == ["thaf.up.railway.app"]

    monkeypatch.setenv("ALLOWED_HOSTS", "https://thaf.example.com/")
    assert validate_production_configuration() == ["thaf.example.com"]

    monkeypatch.setenv(
        "DATABASE_URL",
        f"mysql://root:{'p' * 32}@mysql.railway.internal:3306/railway",
    )
    assert validate_production_configuration() == ["thaf.example.com"]


def test_public_turma_list_and_register_with_turma(client):
    headers = create_coordinator(client)
    assert client.get("/api/v1/auth/turmas").json() == []
    created = client.post(
        "/api/v1/turmas",
        headers=headers,
        json={"codigo_turma": "TDS-2026", "periodo_turma": "Noturno"},
    )
    assert created.status_code == 201
    turma_id = created.json()["id_turma"]

    turmas = client.get("/api/v1/auth/turmas")
    assert turmas.status_code == 200
    assert turmas.json() == [
        {"id_turma": turma_id, "codigo_turma": "TDS-2026", "periodo_turma": "Noturno"}
    ]

    invalid = client.post(
        "/api/v1/auth/register",
        json={
            "nome_usuario": "Aluno turma errada",
            "email_usuario": "turma-errada@estudante.sesisenai.org.br",
            "senha": "senha-segura-de-teste",
            "turma_id": turma_id + 999,
        },
    )
    assert invalid.status_code == 422

    registered = client.post(
        "/api/v1/auth/register",
        json={
            "nome_usuario": "Aluno com turma",
            "email_usuario": "com-turma@estudante.sesisenai.org.br",
            "senha": "senha-segura-de-teste",
            "turma_id": turma_id,
        },
    )
    assert registered.status_code == 201
    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {registered.json()['access_token']}"},
    )
    assert me.json()["turma_id"] == turma_id


def test_resource_sorting_and_field_filters(client):
    headers = create_coordinator(client)
    sector_id = client.post(
        "/api/v1/setores", headers=headers, json={"nome_setor": "Solda"}
    ).json()["id_setor"]
    machine_id = client.post(
        "/api/v1/maquinas",
        headers=headers,
        json={"setor_id": sector_id, "tag_maquina": "S-01", "nome_maquina": "Solda"},
    ).json()["id_maquina"]
    me = client.get("/api/v1/auth/me", headers=headers).json()
    for priority in ("Média", "Alta", "Baixa", "Alta"):
        response = client.post(
            "/api/v1/solicitacoes_servico",
            headers=headers,
            json={
                "maquina_id": machine_id,
                "solicitante_id": me["id_usuario"],
                "descricao_problema": f"Problema {priority}",
                "prioridade_ss": priority,
                "tipo_manutencao": "Corretiva",
            },
        )
        assert response.status_code == 201, response.text

    ascending = client.get(
        "/api/v1/solicitacoes_servico?sort=prioridade_ss&order=asc", headers=headers
    )
    assert ascending.status_code == 200
    assert [item["prioridade_ss"] for item in ascending.json()["items"]] == [
        "Baixa", "Média", "Alta", "Alta"
    ]
    descending = client.get(
        "/api/v1/solicitacoes_servico?sort=prioridade_ss&order=desc", headers=headers
    )
    assert [item["prioridade_ss"] for item in descending.json()["items"]] == [
        "Alta", "Alta", "Média", "Baixa"
    ]

    only_high = client.get(
        "/api/v1/solicitacoes_servico?field=prioridade_ss&value=Alta", headers=headers
    )
    assert only_high.json()["total"] == 2
    by_machine = client.get(
        f"/api/v1/solicitacoes_servico?field=maquina_id&value={machine_id}",
        headers=headers,
    )
    assert by_machine.json()["total"] == 4
    today = datetime.now(timezone.utc).date().isoformat()
    by_day = client.get(
        f"/api/v1/solicitacoes_servico?field=criado_em&value={today}", headers=headers
    )
    assert by_day.json()["total"] == 4

    hidden = client.get(
        "/api/v1/usuarios?sort=senha_hash", headers=headers
    )
    assert hidden.status_code == 422
    unknown = client.get(
        "/api/v1/solicitacoes_servico?field=nao_existe&value=1", headers=headers
    )
    assert unknown.status_code == 422


def test_stock_alerts_are_only_visible_to_management(client):
    coordinator_headers = create_coordinator(client)
    student_response = client.post(
        "/api/v1/auth/register",
        json={
            "nome_usuario": "Aluno dos Alertas",
            "email_usuario": "aluno-alertas@estudante.sesisenai.org.br",
            "senha": "senha-segura-de-teste",
        },
    )
    assert student_response.status_code == 201
    student_headers = {
        "Authorization": f"Bearer {student_response.json()['access_token']}"
    }

    with SessionLocal.begin() as session:
        item = ItemAlmoxarifado(
            nome_ferramenta="Broca 8mm",
            quantidade_atual=0,
            estoque_minimo=2,
        )
        session.add(item)
        session.flush()
        alert = AlertaEstoque(item_id=item.id_ferramenta, mensagem_alerta="Estoque baixo")
        session.add(alert)
        session.flush()
        alert_id = alert.id_alerta

    assert client.get("/api/v1/alertas_estoque", headers=student_headers).status_code == 403
    assert (
        client.get(f"/api/v1/alertas_estoque/{alert_id}", headers=student_headers).status_code
        == 403
    )
    assert client.get("/api/v1/dashboard", headers=student_headers).json()[
        "pending_alert_count"
    ] == 0

    management_list = client.get("/api/v1/alertas_estoque", headers=coordinator_headers)
    assert management_list.status_code == 200
    assert management_list.json()["total"] == 1
    assert client.get("/api/v1/dashboard", headers=coordinator_headers).json()[
        "pending_alert_count"
    ] == 1


def test_only_non_students_can_change_stock_items(client):
    coordinator_headers = create_coordinator(client)
    profiles = client.get("/api/v1/perfis", headers=coordinator_headers).json()["items"]
    profile_ids = {profile["nome_perfil"]: profile["id_perfil"] for profile in profiles}

    def login_as(role):
        email = f"{role}-estoque@example.com"
        created = client.post(
            "/api/v1/usuarios",
            headers=coordinator_headers,
            json={
                "nome_usuario": f"{role.title()} do Estoque",
                "email_usuario": email,
                "senha": "senha-segura-de-teste",
                "perfil_id": profile_ids[role],
            },
        )
        assert created.status_code == 201
        response = client.post(
            "/api/v1/auth/login",
            json={"email": email, "senha": "senha-segura-de-teste"},
        )
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    teacher_headers = login_as("professor")
    manager_headers = login_as("gestor")
    student_response = client.post(
        "/api/v1/auth/register",
        json={
            "nome_usuario": "Aluno do Estoque",
            "email_usuario": "aluno-estoque@estudante.sesisenai.org.br",
            "senha": "senha-segura-de-teste",
        },
    )
    assert student_response.status_code == 201
    student_headers = {
        "Authorization": f"Bearer {student_response.json()['access_token']}"
    }

    item_payload = {
        "nome_ferramenta": "Chave de fenda",
        "quantidade_atual": 5,
        "estoque_minimo": 2,
    }
    assert client.post(
        "/api/v1/itens_almoxarifado", headers=student_headers, json=item_payload
    ).status_code == 403

    created = client.post(
        "/api/v1/itens_almoxarifado", headers=teacher_headers, json=item_payload
    )
    assert created.status_code == 201
    item_id = created.json()["id_ferramenta"]

    assert client.get(
        f"/api/v1/itens_almoxarifado/{item_id}", headers=student_headers
    ).status_code == 200
    assert client.patch(
        f"/api/v1/itens_almoxarifado/{item_id}",
        headers=student_headers,
        json={"quantidade_atual": 99},
    ).status_code == 403
    assert client.delete(
        f"/api/v1/itens_almoxarifado/{item_id}", headers=student_headers
    ).status_code == 403
    assert client.post(
        f"/api/v1/itens_almoxarifado/{item_id}/movimentacao",
        headers=student_headers,
        json={"tipo": "entrada", "quantidade": 1},
    ).status_code == 403

    updated = client.patch(
        f"/api/v1/itens_almoxarifado/{item_id}",
        headers=manager_headers,
        json={"localizacao_gaveta": "Gaveta 3"},
    )
    assert updated.status_code == 200
    assert updated.json()["localizacao_gaveta"] == "Gaveta 3"

    entry = client.post(
        f"/api/v1/itens_almoxarifado/{item_id}/movimentacao",
        headers=teacher_headers,
        json={"tipo": "entrada", "quantidade": 10},
    )
    assert entry.status_code == 200
    assert entry.json()["quantidade_atual"] == 15

    withdrawal = client.post(
        f"/api/v1/itens_almoxarifado/{item_id}/movimentacao",
        headers=coordinator_headers,
        json={"tipo": "saida", "quantidade": 4},
    )
    assert withdrawal.status_code == 200
    assert withdrawal.json()["quantidade_atual"] == 11

    too_much = client.post(
        f"/api/v1/itens_almoxarifado/{item_id}/movimentacao",
        headers=coordinator_headers,
        json={"tipo": "saida", "quantidade": 12},
    )
    assert too_much.status_code == 422
    assert client.post(
        f"/api/v1/itens_almoxarifado/{item_id}/movimentacao",
        headers=coordinator_headers,
        json={"tipo": "entrada", "quantidade": 0},
    ).status_code == 422
