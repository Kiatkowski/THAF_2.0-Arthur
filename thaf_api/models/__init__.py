from thaf_api.models.audit import LogAuditoria, TentativaLogin
from thaf_api.models.authentication import EmailMfaChallenge
from thaf_api.models.identity import Perfil, Turma, Usuario
from thaf_api.models.inventory import (
    AlertaEstoque,
    ItemAlmoxarifado,
    Maquina,
    RegistroQuebra,
    Setor,
)
from thaf_api.models.maintenance import (
    CalendarioPreventivo,
    FotoSolicitacao,
    OrdemServico,
    SolicitacaoCompra,
    SolicitacaoServico,
)

__all__ = [
    "AlertaEstoque",
    "CalendarioPreventivo",
    "EmailMfaChallenge",
    "FotoSolicitacao",
    "ItemAlmoxarifado",
    "LogAuditoria",
    "Maquina",
    "OrdemServico",
    "Perfil",
    "RegistroQuebra",
    "Setor",
    "SolicitacaoCompra",
    "SolicitacaoServico",
    "TentativaLogin",
    "Turma",
    "Usuario",
]
