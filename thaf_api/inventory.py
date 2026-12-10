from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from thaf_api.models import ItemAlmoxarifado, Usuario
from thaf_api.permissions import require_resource_write
from thaf_api.schemas import request_schemas
from thaf_api.security import get_current_user, get_session, write_audit


router = APIRouter(prefix="/api/v1", tags=["almoxarifado"])
ITEM_RESPONSE = request_schemas(ItemAlmoxarifado)[2]
MAX_MOVEMENT = 1_000_000


class StockMovement(BaseModel):
    tipo: Literal["entrada", "saida"]
    quantidade: int = Field(gt=0, le=MAX_MOVEMENT)


@router.post(
    "/itens_almoxarifado/{item_id}/movimentacao",
    response_model=ITEM_RESPONSE,
)
def move_stock(
    item_id: int,
    movement: StockMovement,
    request: Request,
    session: Session = Depends(get_session),
    user: Usuario = Depends(get_current_user),
):
    """Registra entrada ou saída de estoque (somente perfis que não são aluno)."""
    require_resource_write(ItemAlmoxarifado, user, session)
    item = session.get(ItemAlmoxarifado, item_id, with_for_update=True)
    if item is None:
        raise HTTPException(status_code=404, detail="Registro não encontrado.")
    delta = movement.quantidade if movement.tipo == "entrada" else -movement.quantidade
    new_quantity = item.quantidade_atual + delta
    if new_quantity < 0:
        raise HTTPException(
            status_code=422,
            detail=f"Estoque insuficiente: há apenas {item.quantidade_atual} disponível.",
        )
    item.quantidade_atual = new_quantity
    action = "Entrada" if movement.tipo == "entrada" else "Saída"
    write_audit(
        session,
        user,
        request,
        f"{action} de {movement.quantidade} em itens_almoxarifado #{item_id}",
    )
    session.commit()
    session.refresh(item)
    return ITEM_RESPONSE.model_validate(item)
