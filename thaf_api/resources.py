from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError
from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    Integer,
    String,
    case,
    cast,
    func,
    or_,
    select,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.inspection import inspect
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
from thaf_api.permissions import (
    OWNER_FIELDS,
    READ_ONLY_MODELS,
    require_resource_read,
    require_resource_write,
)
from thaf_api.schemas import (
    HIDDEN_FIELDS,
    PageResponse,
    request_schemas,
    validate_student_email,
)
from thaf_api.security import (
    get_current_user,
    get_session,
    hash_password,
    user_role,
    write_audit,
)


MAX_PAGE_SIZE = 100
reference_router = APIRouter(prefix="/api/v1", tags=["references"])
RESOURCES = (
    Turma,
    Usuario,
    LogAuditoria,
    TentativaLogin,
    Setor,
    Maquina,
    ItemAlmoxarifado,
    AlertaEstoque,
    RegistroQuebra,
    SolicitacaoServico,
    OrdemServico,
    SolicitacaoCompra,
    CalendarioPreventivo,
    Perfil,
)
DATE_FILTER_COLUMNS = {
    Usuario: "criado_em",
    LogAuditoria: "criado_em",
    TentativaLogin: "criado_em",
    AlertaEstoque: "criado_em",
    RegistroQuebra: "criado_em",
    SolicitacaoServico: "criado_em",
    OrdemServico: "data_execucao",
    SolicitacaoCompra: "criado_em",
    CalendarioPreventivo: "data_proxima_execucao",
    Maquina: "ultima_manutencao",
}


def _sortable_column(table, name: str):
    if name in HIDDEN_FIELDS or name not in table.c:
        raise HTTPException(
            status_code=422,
            detail="Não é possível ordenar ou filtrar por este campo.",
        )
    return table.c[name]


def _order_expression(table, sort: str, descending: bool):
    column = _sortable_column(table, sort)
    expression = column
    if isinstance(column.type, Enum) and column.type.enums:
        # Ordena pela ordem lógica do Enum (ex.: Baixa < Média < Alta),
        # e não pela ordem alfabética.
        expression = case(
            {value: index for index, value in enumerate(column.type.enums)},
            value=column,
            else_=len(column.type.enums),
        )
    ordered = expression.desc() if descending else expression.asc()
    # Valores vazios sempre vão para o fim da lista.
    return [case((column.is_(None), 1), else_=0), ordered]


def _field_condition(table, name: str, value: str):
    column = _sortable_column(table, name)
    column_type = column.type
    if value == "":
        return column.is_(None)
    if isinstance(column_type, Boolean):
        if value.lower() not in {"true", "false"}:
            raise HTTPException(status_code=422, detail="Valor de filtro inválido.")
        return column.is_(value.lower() == "true")
    if isinstance(column_type, Integer):
        try:
            return column == int(value)
        except ValueError:
            raise HTTPException(
                status_code=422, detail="Valor de filtro inválido."
            ) from None
    if isinstance(column_type, DateTime):
        try:
            day = date.fromisoformat(value[:10])
        except ValueError:
            raise HTTPException(
                status_code=422, detail="Valor de filtro inválido."
            ) from None
        start = datetime.combine(day, time.min)
        return (column >= start) & (column < start + timedelta(days=1))
    return cast(column, String) == value


@reference_router.get(
    "/professores",
    response_model=PageResponse,
    dependencies=[Depends(get_current_user)],
)
def list_professor_options(
    limit: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
):
    professor_filter = func.lower(Perfil.nome_perfil) == "professor"
    total = session.scalar(
        select(func.count(Usuario.id_usuario))
        .join(Perfil, Usuario.perfil_id == Perfil.id_perfil)
        .where(professor_filter)
    ) or 0
    rows = session.execute(
        select(Usuario.id_usuario, Usuario.nome_usuario)
        .join(Perfil, Usuario.perfil_id == Perfil.id_perfil)
        .where(professor_filter)
        .order_by(Usuario.nome_usuario, Usuario.id_usuario)
        .limit(limit)
        .offset(offset)
    ).all()
    return {
        "items": [
            {"id_usuario": row.id_usuario, "nome_usuario": row.nome_usuario}
            for row in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def _flush_or_conflict(session: Session) -> None:
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="A operação viola uma restrição de integridade ou uma referência existente.",
        ) from None


def _commit_or_conflict(session: Session) -> None:
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=409,
            detail="A operação viola uma restrição de integridade ou uma referência existente.",
        ) from None


def _validate_payload(schema, payload):
    try:
        return schema.model_validate(payload).model_dump(exclude_unset=True)
    except ValidationError as error:
        raise HTTPException(
            status_code=422, detail=jsonable_encoder(error.errors())
        ) from None


def _apply_filters(
    model,
    query,
    conditions,
    *,
    q: str | None,
    status_filter: str | None,
    profile_id: int | None,
    date_from: date | None,
    date_to: date | None,
    table,
):
    if q:
        searchable = [
            cast(table.c[column.key], String).ilike(f"%{q}%")
            for column in table.columns
            if isinstance(column.type, String)
        ]
        if searchable:
            conditions.append(or_(*searchable))
    if status_filter is not None:
        status_name = "status" if "status" in table.c else "status_vivo"
        if status_name not in table.c:
            raise HTTPException(
                status_code=422,
                detail="Este recurso não possui um campo de status filtrável.",
            )
        conditions.append(getattr(model, status_name) == status_filter)
    if profile_id is not None:
        if model is not Usuario:
            raise HTTPException(
                status_code=422,
                detail="O filtro de perfil está disponível somente para usuários.",
            )
        conditions.append(Usuario.perfil_id == profile_id)
    if date_from or date_to:
        date_name = DATE_FILTER_COLUMNS.get(model)
        if not date_name or date_name not in table.c:
            date_name = None
        if date_name is None:
            raise HTTPException(
                status_code=422,
                detail="Este recurso não possui um campo de data filtrável.",
            )
        date_column = getattr(model, date_name)
        if date_from and date_to and date_from > date_to:
            raise HTTPException(
                status_code=422,
                detail="A data inicial não pode ser posterior à data final.",
            )
        if isinstance(table.c[date_name].type, DateTime):
            if date_from:
                conditions.append(
                    date_column >= datetime.combine(date_from, time.min)
                )
            if date_to:
                conditions.append(
                    date_column < datetime.combine(date_to + timedelta(days=1), time.min)
                )
        else:
            if date_from:
                conditions.append(date_column >= date_from)
            if date_to:
                conditions.append(date_column <= date_to)
    return query.where(*conditions)


def make_resource_router(model):
    router = APIRouter(prefix=f"/{model.__tablename__}", tags=[model.__tablename__])
    create_schema, update_schema, response_schema = request_schemas(model)
    primary_key = inspect(model).primary_key[0]
    key_name = primary_key.key
    table = inspect(model).local_table

    def list_items(
        limit: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
        offset: int = Query(default=0, ge=0),
        q: str | None = Query(default=None, min_length=1, max_length=100),
        status_filter: str | None = Query(default=None, alias="status", max_length=50),
        profile_id: int | None = Query(default=None, ge=1),
        date_from: date | None = Query(default=None),
        date_to: date | None = Query(default=None),
        sort: str | None = Query(default=None, max_length=64),
        order: str = Query(default="asc", pattern="^(asc|desc)$"),
        field: str | None = Query(default=None, max_length=64),
        value: str | None = Query(default=None, max_length=255),
        session: Session = Depends(get_session),
        user: Usuario = Depends(get_current_user),
    ):
        role = require_resource_read(model, user, session)
        conditions = []
        if field is not None:
            conditions.append(_field_condition(table, field, value or ""))
        ordering = (
            _order_expression(table, sort, order == "desc") if sort else []
        )
        owner_field = OWNER_FIELDS.get(model)
        if role == "aluno" and owner_field:
            conditions.append(getattr(model, owner_field) == user.id_usuario)
        query = _apply_filters(
            model,
            select(model),
            conditions,
            q=q,
            status_filter=status_filter,
            profile_id=profile_id,
            date_from=date_from,
            date_to=date_to,
            table=table,
        )
        count_query = _apply_filters(
            model,
            select(func.count()).select_from(model),
            conditions.copy(),
            q=q,
            status_filter=status_filter,
            profile_id=profile_id,
            date_from=date_from,
            date_to=date_to,
            table=table,
        )
        total = session.scalar(count_query) or 0
        rows = session.scalars(
            query.order_by(*ordering, primary_key).limit(limit).offset(offset)
        ).all()
        return {
            "items": [
                response_schema.model_validate(row).model_dump(mode="json")
                for row in rows
            ],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    def get_item(
        item_id: int,
        session: Session = Depends(get_session),
        user: Usuario = Depends(get_current_user),
    ):
        role = require_resource_read(model, user, session)
        item = session.get(model, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Registro não encontrado.")
        owner_field = OWNER_FIELDS.get(model)
        if role == "aluno" and owner_field and getattr(item, owner_field) != user.id_usuario:
            raise HTTPException(status_code=404, detail="Registro não encontrado.")
        return response_schema.model_validate(item)

    def create_item(
        request: Request,
        payload: dict = Body(...),
        session: Session = Depends(get_session),
        user: Usuario = Depends(get_current_user),
    ):
        role = require_resource_write(model, user, session, creating=True)
        values = _validate_payload(create_schema, payload)

        owner_field = OWNER_FIELDS.get(model)
        if owner_field and role == "aluno":
            values[owner_field] = user.id_usuario
        elif owner_field and values.get(owner_field) is None:
            raise HTTPException(
                status_code=422,
                detail=f"O campo {owner_field} é obrigatório para este perfil.",
            )
        if model is Usuario:
            profile_name = session.scalar(
                select(func.lower(Perfil.nome_perfil)).where(
                    Perfil.id_perfil == values["perfil_id"]
                )
            )
            if profile_name == "aluno":
                try:
                    validate_student_email(values["email_usuario"])
                except ValueError as error:
                    raise HTTPException(status_code=422, detail=str(error)) from None
            password = values.pop("senha")
            values["senha_hash"] = hash_password(password)

        item = model(**values)
        if model is Usuario:
            item.email_usuario = item.email_usuario.lower()
        session.add(item)
        _flush_or_conflict(session)
        write_audit(
            session,
            user,
            request,
            f"Criou {model.__tablename__} #{getattr(item, key_name)}",
        )
        _commit_or_conflict(session)
        session.refresh(item)
        return response_schema.model_validate(item)

    def update_item(
        item_id: int,
        request: Request,
        payload: dict = Body(...),
        session: Session = Depends(get_session),
        user: Usuario = Depends(get_current_user),
    ):
        require_resource_write(model, user, session)
        item = session.get(model, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Registro não encontrado.")
        values = _validate_payload(update_schema, payload)
        if not values:
            raise HTTPException(status_code=422, detail="Informe ao menos um campo.")
        if model is Usuario and (
            "email_usuario" in values
            or (
                values.get("perfil_id") is not None
                and values["perfil_id"] != item.perfil_id
            )
        ):
            profile_id = values.get("perfil_id", item.perfil_id)
            profile_name = session.scalar(
                select(func.lower(Perfil.nome_perfil)).where(
                    Perfil.id_perfil == profile_id
                )
            )
            email = values.get("email_usuario", item.email_usuario)
            if profile_name == "aluno":
                try:
                    validate_student_email(email)
                except ValueError as error:
                    raise HTTPException(status_code=422, detail=str(error)) from None
        if model is Usuario and values.get("perfil_id") is not None:
            new_role = session.scalar(
                select(Perfil.nome_perfil).where(Perfil.id_perfil == values["perfil_id"])
            )
            if (
                user_role(session, item) == "coordenador"
                and (new_role is None or new_role.lower() != "coordenador")
            ):
                coordinator_count = session.scalar(
                    select(func.count(Usuario.id_usuario))
                    .join(Perfil, Usuario.perfil_id == Perfil.id_perfil)
                    .where(func.lower(Perfil.nome_perfil) == "coordenador")
                )
                if coordinator_count <= 1:
                    raise HTTPException(
                        status_code=409,
                        detail="O sistema precisa manter ao menos um coordenador.",
                    )
        for field, value in values.items():
            if model is Usuario and field == "senha":
                setattr(item, "senha_hash", hash_password(value))
                continue
            column = table.c[field]
            if value is None and not column.nullable:
                raise HTTPException(
                    status_code=422,
                    detail=f"O campo {field} não aceita valor nulo.",
                )
            if model is Usuario and field == "email_usuario":
                value = value.lower()
            setattr(item, field, value)
        _flush_or_conflict(session)
        write_audit(session, user, request, f"Atualizou {model.__tablename__} #{item_id}")
        _commit_or_conflict(session)
        session.refresh(item)
        return response_schema.model_validate(item)

    def delete_item(
        item_id: int,
        request: Request,
        session: Session = Depends(get_session),
        user: Usuario = Depends(get_current_user),
    ):
        role = require_resource_write(model, user, session)
        item = session.get(model, item_id)
        if item is None:
            raise HTTPException(status_code=404, detail="Registro não encontrado.")
        if model is Usuario and item.id_usuario == user.id_usuario:
            raise HTTPException(status_code=409, detail="Não é permitido excluir a própria conta.")
        if model is Usuario:
            if user_role(session, item) == "coordenador":
                coordinators = session.scalar(
                    select(func.count(Usuario.id_usuario))
                    .join(Perfil, Usuario.perfil_id == Perfil.id_perfil)
                    .where(func.lower(Perfil.nome_perfil) == "coordenador")
                )
                if coordinators <= 1:
                    raise HTTPException(
                        status_code=409,
                        detail="O sistema precisa manter ao menos um coordenador.",
                    )
        session.delete(item)
        write_audit(
            session,
            user,
            request,
            f"Removeu {model.__tablename__} #{item_id} (perfil {role})",
        )
        _commit_or_conflict(session)
        return {"detail": "Registro removido."}

    list_items.__annotations__["return"] = PageResponse
    get_item.__annotations__["return"] = response_schema
    create_item.__annotations__["payload"] = create_schema
    create_item.__annotations__["return"] = response_schema
    update_item.__annotations__["payload"] = update_schema
    update_item.__annotations__["return"] = response_schema
    router.get("", response_model=PageResponse)(list_items)
    router.get("/{item_id}", response_model=response_schema)(get_item)
    if model not in READ_ONLY_MODELS:
        router.post("", response_model=response_schema, status_code=201)(create_item)
        router.patch("/{item_id}", response_model=response_schema)(update_item)
        router.delete("/{item_id}")(delete_item)
    return router
