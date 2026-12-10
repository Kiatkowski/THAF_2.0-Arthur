"""Fotos das solicitações de serviço.

As fotos são enviadas como o corpo bruto da requisição (``Content-Type``
``image/jpeg``, ``image/png`` ou ``image/webp``) e guardadas no banco, que é
o armazenamento persistente do deploy no Railway.
"""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from thaf_api.models import FotoSolicitacao, SolicitacaoServico, Usuario
from thaf_api.security import get_current_user, get_session, user_role, write_audit


MAX_PHOTO_BYTES = 5 * 1024 * 1024
MAX_PHOTOS_PER_REQUEST = 10
STAFF_ROLES = {"coordenador", "gestor", "professor"}
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}

router = APIRouter(
    prefix="/api/v1/solicitacoes_servico/{id_ss}/fotos",
    tags=["solicitacoes_servico"],
)


def _detected_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _photo_metadata(photo: FotoSolicitacao) -> dict:
    return {
        "id_foto": photo.id_foto,
        "solicitacao_id": photo.solicitacao_id,
        "enviado_por_id": photo.enviado_por_id,
        "tipo_conteudo": photo.tipo_conteudo,
        "tamanho_bytes": photo.tamanho_bytes,
        "criado_em": photo.criado_em.isoformat() if photo.criado_em else None,
    }


def _visible_request(
    id_ss: int, user: Usuario, session: Session
) -> tuple[SolicitacaoServico, str]:
    role = user_role(session, user)
    item = session.get(SolicitacaoServico, id_ss)
    if item is None or (role == "aluno" and item.solicitante_id != user.id_usuario):
        raise HTTPException(status_code=404, detail="Solicitação não encontrada.")
    return item, role


@router.get("")
def list_photos(
    id_ss: int,
    session: Session = Depends(get_session),
    user: Usuario = Depends(get_current_user),
):
    _visible_request(id_ss, user, session)
    photos = session.scalars(
        select(FotoSolicitacao)
        .where(FotoSolicitacao.solicitacao_id == id_ss)
        .order_by(FotoSolicitacao.id_foto)
    ).all()
    return {"items": [_photo_metadata(photo) for photo in photos]}


@router.post("", status_code=201)
async def upload_photo(
    id_ss: int,
    request: Request,
    session: Session = Depends(get_session),
    user: Usuario = Depends(get_current_user),
):
    _item, role = _visible_request(id_ss, user, session)
    if role not in STAFF_ROLES | {"aluno"}:
        raise HTTPException(status_code=403, detail="Sem permissão para esta operação.")

    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=413, detail="A foto deve ter no máximo 5 MB.")
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > MAX_PHOTO_BYTES:
            raise HTTPException(status_code=413, detail="A foto deve ter no máximo 5 MB.")
    if not data:
        raise HTTPException(status_code=422, detail="Envie a imagem no corpo da requisição.")
    content_type = _detected_type(bytes(data[:16]))
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=415, detail="Envie uma foto em JPEG, PNG ou WebP."
        )

    existing = session.scalar(
        select(func.count(FotoSolicitacao.id_foto)).where(
            FotoSolicitacao.solicitacao_id == id_ss
        )
    ) or 0
    if existing >= MAX_PHOTOS_PER_REQUEST:
        raise HTTPException(
            status_code=409,
            detail=f"Cada solicitação aceita no máximo {MAX_PHOTOS_PER_REQUEST} fotos.",
        )

    photo = FotoSolicitacao(
        solicitacao_id=id_ss,
        enviado_por_id=user.id_usuario,
        tipo_conteudo=content_type,
        tamanho_bytes=len(data),
        dados=bytes(data),
    )
    session.add(photo)
    session.flush()
    write_audit(
        session,
        user,
        request,
        f"Anexou foto #{photo.id_foto} à solicitacoes_servico #{id_ss}",
    )
    session.commit()
    session.refresh(photo)
    return _photo_metadata(photo)


@router.get("/{id_foto}")
def download_photo(
    id_ss: int,
    id_foto: int,
    session: Session = Depends(get_session),
    user: Usuario = Depends(get_current_user),
):
    _visible_request(id_ss, user, session)
    photo = session.get(FotoSolicitacao, id_foto)
    if photo is None or photo.solicitacao_id != id_ss:
        raise HTTPException(status_code=404, detail="Foto não encontrada.")
    return Response(
        content=photo.dados,
        media_type=photo.tipo_conteudo,
        headers={"Cache-Control": "private, no-store"},
    )


@router.delete("/{id_foto}")
def delete_photo(
    id_ss: int,
    id_foto: int,
    request: Request,
    session: Session = Depends(get_session),
    user: Usuario = Depends(get_current_user),
):
    _item, role = _visible_request(id_ss, user, session)
    photo = session.get(FotoSolicitacao, id_foto)
    if photo is None or photo.solicitacao_id != id_ss:
        raise HTTPException(status_code=404, detail="Foto não encontrada.")
    if role not in STAFF_ROLES and photo.enviado_por_id != user.id_usuario:
        raise HTTPException(status_code=403, detail="Sem permissão para esta operação.")
    session.delete(photo)
    write_audit(
        session,
        user,
        request,
        f"Removeu foto #{id_foto} da solicitacoes_servico #{id_ss}",
    )
    session.commit()
    return {"detail": "Foto removida."}
