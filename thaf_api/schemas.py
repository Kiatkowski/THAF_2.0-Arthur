from typing import Any, Literal, get_args, get_origin, get_type_hints

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    create_model,
    field_validator,
)
from sqlalchemy.inspection import inspect
from sqlalchemy.orm import Mapped

from thaf_api.models import (
    ItemAlmoxarifado,
    OrdemServico,
    Perfil,
    SolicitacaoCompra,
    Usuario,
)


HIDDEN_FIELDS = {"senha_hash", "email_hash"}
SERVER_MANAGED_FIELDS = {"criado_em", "atualizado_em"}
PASSWORD_FIELD = "senha"
STUDENT_EMAIL_DOMAIN = "estudante.sesisenai.org.br"
STUDENT_EMAIL_ERROR = (
    "Apenas perfis do SENAI podem acessar. "
    f"Use um e-mail @{STUDENT_EMAIL_DOMAIN}."
)
OWNER_FIELDS = {
    "solicitacoes_servico": "solicitante_id",
    "solicitacoes_compras": "solicitante_id",
    "registros_quebra": "usuario_id",
}


def validate_student_email(email: str) -> str:
    if email.rpartition("@")[2].lower() != STUDENT_EMAIL_DOMAIN:
        raise ValueError(STUDENT_EMAIL_ERROR)
    return email


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(InputModel):
    email: EmailStr = Field(max_length=100)
    senha: str = Field(min_length=1, max_length=256)


class RegisterRequest(InputModel):
    nome_usuario: str = Field(min_length=1, max_length=100)
    email_usuario: EmailStr = Field(max_length=100)
    senha: str = Field(min_length=12, max_length=128)
    turma_id: int | None = None

    @field_validator("email_usuario")
    @classmethod
    def require_student_email_domain(cls, value: str) -> str:
        return validate_student_email(value)


class BootstrapRequest(InputModel):
    token: str = Field(min_length=1, max_length=512)
    nome_usuario: str = Field(min_length=1, max_length=100)
    email_usuario: EmailStr = Field(max_length=100)
    senha: str = Field(min_length=12, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class MfaChallengeResponse(BaseModel):
    mfa_required: bool = True
    challenge_id: str
    expires_in: int


class MfaVerifyRequest(InputModel):
    challenge_id: str = Field(min_length=32, max_length=64)
    code: str = Field(pattern=r"^[0-9]{6}$")


class TurmaOption(BaseModel):
    id_turma: int
    codigo_turma: str
    periodo_turma: str


class UserSummary(BaseModel):
    id_usuario: int
    nome_usuario: str
    email_usuario: str
    perfil: str
    turma_id: int | None


class PageResponse(BaseModel):
    items: list[dict]
    total: int
    limit: int
    offset: int


class DashboardResponse(BaseModel):
    machine_count: int
    request_count: int
    open_request_count: int
    pending_alert_count: int
    active_preventive_count: int
    request_status_counts: dict[str, int]
    machine_status_counts: dict[str, int]
    recent_requests: list[dict[str, Any]]


def _model_annotations(model):
    annotations = get_type_hints(model)
    return {
        name: get_args(annotation)[0]
        if get_origin(annotation) is Mapped
        else annotation
        for name, annotation in annotations.items()
    }


def request_schemas(model):
    mapper = inspect(model)
    annotations = _model_annotations(model)
    create_fields = {}
    update_fields = {}

    for column in mapper.columns:
        name = column.key
        if (
            column.primary_key
            or name in HIDDEN_FIELDS
            or name in SERVER_MANAGED_FIELDS
        ):
            continue

        annotation = annotations[name]
        if getattr(column.type, "enums", None):
            annotation = Literal.__getitem__(tuple(column.type.enums))
        elif model is Perfil and name == "nome_perfil":
            annotation = Literal["coordenador", "gestor", "professor", "aluno"]
        elif model is Usuario and name == "email_usuario":
            annotation = EmailStr
        if column.nullable:
            annotation = annotation | None
            create_default = None
        elif column.default is not None or column.server_default is not None:
            create_default = None
        else:
            create_default = ...

        if OWNER_FIELDS.get(model.__tablename__) == name:
            create_default = None

        constraints = {}
        if model is Usuario and name == "email_usuario":
            constraints["max_length"] = 100
        if (model, name) in {
            (ItemAlmoxarifado, "quantidade_atual"),
            (ItemAlmoxarifado, "estoque_minimo"),
        }:
            constraints["ge"] = 0
        elif (model, name) in {
            (OrdemServico, "quantidade_pessoas"),
            (SolicitacaoCompra, "quantidade_solicitacao"),
        }:
            constraints["ge"] = 1
        create_default = (
            Field(default=create_default, **constraints)
            if constraints
            else create_default
        )
        update_default = Field(default=None, **constraints) if constraints else None
        create_fields[name] = (annotation, create_default)
        update_fields[name] = (annotation | None, update_default)

    if model is Usuario:
        create_fields[PASSWORD_FIELD] = (
            str,
            Field(min_length=12, max_length=128),
        )
        update_fields[PASSWORD_FIELD] = (
            str | None,
            Field(default=None, min_length=12, max_length=128),
        )

    create_schema = create_model(
        f"{model.__name__}Create",
        __config__=ConfigDict(extra="forbid"),
        **create_fields,
    )
    update_schema = create_model(
        f"{model.__name__}Update",
        __config__=ConfigDict(extra="forbid"),
        **update_fields,
    )
    response_fields = {}
    for column in mapper.columns:
        if column.key in HIDDEN_FIELDS:
            continue
        annotation = annotations[column.key]
        if column.nullable:
            annotation = annotation | None
        response_fields[column.key] = (annotation, ...)
    response_schema = create_model(
        f"{model.__name__}Response",
        __config__=ConfigDict(from_attributes=True),
        **response_fields,
    )
    return create_schema, update_schema, response_schema
