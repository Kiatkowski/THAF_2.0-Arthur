from thaf_api.core.database import SessionLocal
from thaf_api.models import FotoSolicitacao, Maquina, Setor, SolicitacaoServico
from tests.test_api import create_coordinator


JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64 + b"\xff\xd9"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def _register_student(client, email):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "nome_usuario": "Aluno das Fotos",
            "email_usuario": email,
            "senha": "senha-segura-de-teste",
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _create_request(solicitante_id):
    with SessionLocal.begin() as session:
        sector = Setor(nome_setor=f"Setor {solicitante_id}")
        session.add(sector)
        session.flush()
        machine = Maquina(
            setor_id=sector.id_setor,
            tag_maquina=f"FOTO-{solicitante_id}",
            nome_maquina="Torno",
        )
        session.add(machine)
        session.flush()
        item = SolicitacaoServico(
            maquina_id=machine.id_maquina,
            solicitante_id=solicitante_id,
            descricao_problema="Vazamento de óleo",
        )
        session.add(item)
        session.flush()
        return item.id_ss


def test_student_attaches_and_views_photos_of_own_request(client):
    coordinator_headers = create_coordinator(client)
    student_headers = _register_student(
        client, "aluno-fotos@estudante.sesisenai.org.br"
    )
    student_id = client.get("/api/v1/auth/me", headers=student_headers).json()[
        "id_usuario"
    ]
    id_ss = _create_request(student_id)
    base = f"/api/v1/solicitacoes_servico/{id_ss}/fotos"

    uploaded = client.post(
        base,
        content=JPEG,
        headers={**student_headers, "Content-Type": "image/jpeg"},
    )
    assert uploaded.status_code == 201
    photo = uploaded.json()
    assert photo["tipo_conteudo"] == "image/jpeg"
    assert photo["tamanho_bytes"] == len(JPEG)

    listing = client.get(base, headers=coordinator_headers)
    assert listing.status_code == 200
    assert [item["id_foto"] for item in listing.json()["items"]] == [photo["id_foto"]]

    image = client.get(f"{base}/{photo['id_foto']}", headers=student_headers)
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/jpeg"
    assert image.content == JPEG

    # A foto continua guardada no banco.
    with SessionLocal() as session:
        stored = session.get(FotoSolicitacao, photo["id_foto"])
        assert stored.dados == JPEG

    removed = client.delete(f"{base}/{photo['id_foto']}", headers=coordinator_headers)
    assert removed.status_code == 200
    assert client.get(base, headers=student_headers).json()["items"] == []


def test_photo_upload_rejects_other_students_and_non_images(client):
    coordinator_headers = create_coordinator(client)
    coordinator_id = client.get(
        "/api/v1/auth/me", headers=coordinator_headers
    ).json()["id_usuario"]
    student_headers = _register_student(
        client, "aluno-curioso@estudante.sesisenai.org.br"
    )
    id_ss = _create_request(coordinator_id)
    base = f"/api/v1/solicitacoes_servico/{id_ss}/fotos"

    assert client.get(base, headers=student_headers).status_code == 404
    assert (
        client.post(
            base,
            content=PNG,
            headers={**student_headers, "Content-Type": "image/png"},
        ).status_code
        == 404
    )
    not_image = client.post(
        base,
        content=b"<svg></svg>",
        headers={**coordinator_headers, "Content-Type": "image/svg+xml"},
    )
    assert not_image.status_code == 415
    too_big = client.post(
        base,
        content=JPEG + b"\x00" * (5 * 1024 * 1024),
        headers={**coordinator_headers, "Content-Type": "image/jpeg"},
    )
    assert too_big.status_code == 413
    assert client.post(base, content=PNG).status_code == 401


def test_photos_are_removed_with_their_request(client):
    coordinator_headers = create_coordinator(client)
    coordinator_id = client.get(
        "/api/v1/auth/me", headers=coordinator_headers
    ).json()["id_usuario"]
    id_ss = _create_request(coordinator_id)
    response = client.post(
        f"/api/v1/solicitacoes_servico/{id_ss}/fotos",
        content=PNG,
        headers={**coordinator_headers, "Content-Type": "image/png"},
    )
    assert response.status_code == 201
    assert (
        client.delete(
            f"/api/v1/solicitacoes_servico/{id_ss}", headers=coordinator_headers
        ).status_code
        == 200
    )
    with SessionLocal() as session:
        assert session.get(FotoSolicitacao, response.json()["id_foto"]) is None
