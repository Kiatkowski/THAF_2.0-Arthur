from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from thaf_api.models import (
    AlertaEstoque,
    CalendarioPreventivo,
    Maquina,
    SolicitacaoServico,
    Usuario,
)
from thaf_api.permissions import (
    OWNER_FIELDS,
    STAFF_WRITE_ROLES,
    require_resource_read,
)
from thaf_api.schemas import DashboardResponse, request_schemas
from thaf_api.security import get_current_user, get_session


router = APIRouter(prefix="/api/v1", tags=["dashboard"])
REQUEST_STATUSES = (
    "Aberta",
    "Em Análise",
    "Aguardando Peças",
    "Execução",
    "Validação",
    "Concluída",
)
MACHINE_STATUSES = ("Operando", "Manutenção", "Parado", "Crítico")
REQUEST_RESPONSE = request_schemas(SolicitacaoServico)[2]


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard(
    session: Session = Depends(get_session),
    user: Usuario = Depends(get_current_user),
):
    role = require_resource_read(SolicitacaoServico, user, session)
    request_conditions = []
    owner_field = OWNER_FIELDS.get(SolicitacaoServico)
    if role == "aluno" and owner_field:
        request_conditions.append(
            getattr(SolicitacaoServico, owner_field) == user.id_usuario
        )

    requests_by_status = dict(
        session.execute(
            select(SolicitacaoServico.status, func.count(SolicitacaoServico.id_ss))
            .where(*request_conditions)
            .group_by(SolicitacaoServico.status)
        ).all()
    )
    machines_by_status = dict(
        session.execute(
            select(Maquina.status_vivo, func.count(Maquina.id_maquina))
            .group_by(Maquina.status_vivo)
        ).all()
    )
    request_count = sum(requests_by_status.values())
    open_request_count = sum(
        count
        for status, count in requests_by_status.items()
        if status != "Concluída"
    )
    request_query = select(SolicitacaoServico).where(*request_conditions)
    recent_requests = session.scalars(
        request_query.order_by(SolicitacaoServico.id_ss.desc()).limit(5)
    ).all()
    response_schema = REQUEST_RESPONSE

    return {
        "machine_count": session.scalar(select(func.count(Maquina.id_maquina))) or 0,
        "request_count": request_count,
        "open_request_count": open_request_count,
        # Alertas de estoque são exclusivos da gestão (coordenador e gestor).
        "pending_alert_count": (
            session.scalar(
                select(func.count(AlertaEstoque.id_alerta)).where(
                    AlertaEstoque.status == "Pendente"
                )
            )
            or 0
        )
        if role in STAFF_WRITE_ROLES
        else 0,
        "active_preventive_count": session.scalar(
            select(func.count(CalendarioPreventivo.id_calendario)).where(
                CalendarioPreventivo.status.not_in(("Concluída", "Cancelada"))
            )
        )
        or 0,
        "request_status_counts": {
            status: requests_by_status.get(status, 0) for status in REQUEST_STATUSES
        },
        "machine_status_counts": {
            status: machines_by_status.get(status, 0) for status in MACHINE_STATUSES
        },
        "recent_requests": [
            REQUEST_RESPONSE.model_validate(item).model_dump(mode="json")
            for item in recent_requests
        ],
    }
