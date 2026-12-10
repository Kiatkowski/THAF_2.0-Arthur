from fastapi import HTTPException
from sqlalchemy.orm import Session

from thaf_api.models import (
    AlertaEstoque,
    CalendarioPreventivo,
    ItemAlmoxarifado,
    LogAuditoria,
    Maquina,
    OrdemServico,
    Perfil,
    RegistroQuebra,
    Setor,
    SolicitacaoCompra,
    SolicitacaoServico,
    TentativaLogin,
    Turma,
    Usuario,
)
from thaf_api.security import user_role


READ_ONLY_MODELS = {Perfil, LogAuditoria, TentativaLogin}
ADMIN_ONLY_MODELS = {Usuario, Turma}
STAFF_WRITE_ROLES = {"coordenador", "gestor"}
MODEL_WRITE_ROLES = {
    Setor: {"coordenador", "gestor"},
    Maquina: {"coordenador", "gestor", "professor"},
    ItemAlmoxarifado: {"coordenador", "gestor", "professor"},
    AlertaEstoque: {"coordenador", "gestor"},
    RegistroQuebra: {"coordenador", "gestor", "professor", "aluno"},
    SolicitacaoServico: {"coordenador", "gestor", "professor", "aluno"},
    OrdemServico: {"coordenador", "gestor", "professor"},
    SolicitacaoCompra: {"coordenador", "gestor", "professor", "aluno"},
    CalendarioPreventivo: {"coordenador", "gestor", "professor"},
}
OWNER_FIELDS = {
    SolicitacaoServico: "solicitante_id",
    SolicitacaoCompra: "solicitante_id",
    RegistroQuebra: "usuario_id",
}


def require_resource_read(model, user: Usuario, session: Session) -> str:
    role = user_role(session, user)
    if model in {LogAuditoria, TentativaLogin} and role not in STAFF_WRITE_ROLES:
        raise HTTPException(status_code=403, detail="Sem permissão para consultar auditoria.")
    if model is Usuario and role not in {"coordenador", "gestor"}:
        raise HTTPException(status_code=403, detail="Sem permissão para consultar usuários.")
    if model is AlertaEstoque and role not in STAFF_WRITE_ROLES:
        raise HTTPException(
            status_code=403,
            detail="Alertas de estoque são exclusivos da gestão.",
        )
    return role


def require_resource_write(
    model,
    user: Usuario,
    session: Session,
    *,
    creating: bool = False,
) -> str:
    role = user_role(session, user)
    if model in READ_ONLY_MODELS:
        raise HTTPException(status_code=405, detail="Este recurso é somente leitura.")
    if model in ADMIN_ONLY_MODELS:
        allowed = role == "coordenador"
    else:
        allowed = role in MODEL_WRITE_ROLES.get(model, STAFF_WRITE_ROLES)
    if role == "aluno" and not creating:
        allowed = False
    if not allowed:
        raise HTTPException(status_code=403, detail="Sem permissão para esta operação.")
    return role
