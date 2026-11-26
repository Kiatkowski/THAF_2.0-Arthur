from datetime import date, time, timedelta

from sqlalchemy import func, select

from database import SessionLocal
from init_db import initialize_database
from models import (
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
    Turma,
    Usuario,
)


MINIMO_POR_TABELA = 20
HASH_DEMO_SEM_LOGIN = "!conta-de-demonstracao-sem-login!"
CODIGOS_TURMA = [
    "MA-78",
    "MM-76",
    "MM-77",
    "MM-78",
    "MM-79",
    "MM-80",
    *[f"MA-{numero}" for numero in range(80, 94)],
]
NOMES_SETORES = [
    "Usinagem",
    "Caldeiraria",
    "Ajustagem",
    "Suprimentos",
    *[f"Setor demonstrativo {numero:02d}" for numero in range(5, 21)],
]


def _count(session, model) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def _fill_to_20(session, model, factory) -> None:
    for numero in range(_count(session, model) + 1, MINIMO_POR_TABELA + 1):
        session.add(factory(numero))
    session.flush()


def seed_demo_data() -> None:
    initialize_database()

    with SessionLocal.begin() as session:
        codigos_existentes = set(session.scalars(select(Turma.codigo_turma)))
        for codigo in CODIGOS_TURMA:
            if codigo not in codigos_existentes:
                session.add(
                    Turma(
                        codigo_turma=codigo,
                        periodo_turma=(
                            "Primeiro Turno" if codigo.startswith("MM-") else "Segundo Turno"
                        ),
                    )
                )
        session.flush()

        turmas = list(
            session.scalars(select(Turma).order_by(Turma.id_turma))
        )
        numero_turma = 94
        while _count(session, Turma) < MINIMO_POR_TABELA:
            codigo = f"MA-{numero_turma}"
            session.add(Turma(codigo_turma=codigo, periodo_turma="Segundo Turno"))
            numero_turma += 1
            session.flush()
        turmas = list(session.scalars(select(Turma).order_by(Turma.id_turma)))

        setores_existentes = set(session.scalars(select(Setor.nome_setor)))
        for nome in NOMES_SETORES:
            if nome not in setores_existentes:
                session.add(
                    Setor(
                        nome_setor=nome,
                        descricao_setor="Setor para dados de demonstração.",
                    )
                )
        session.flush()
        setores = list(session.scalars(select(Setor).order_by(Setor.id_setor)))

        perfis = {
            perfil.nome_perfil: perfil.id_perfil
            for perfil in session.scalars(select(Perfil))
        }
        if "aluno" not in perfis or "professor" not in perfis:
            raise RuntimeError("Os perfis iniciais de aluno e professor são necessários.")

        emails_existentes = set(session.scalars(select(Usuario.email_usuario)))
        usuarios_novos = []
        if "aluno@demo.invalid" not in emails_existentes:
            usuarios_novos.append(
                Usuario(
                    perfil_id=perfis["aluno"],
                    turma_id=turmas[0].id_turma,
                    nome_usuario="Aluno de demonstração",
                    email_usuario="aluno@demo.invalid",
                    senha_hash=HASH_DEMO_SEM_LOGIN,
                )
            )
        if "professor@demo.invalid" not in emails_existentes:
            usuarios_novos.append(
                Usuario(
                    perfil_id=perfis["professor"],
                    nome_usuario="Professor de demonstração",
                    email_usuario="professor@demo.invalid",
                    senha_hash=HASH_DEMO_SEM_LOGIN,
                )
            )
        for numero in range(1, 15):
            email = f"aluno{numero:02d}@demo.invalid"
            if email not in emails_existentes:
                usuarios_novos.append(
                    Usuario(
                        perfil_id=perfis["aluno"],
                        turma_id=turmas[numero % len(turmas)].id_turma,
                        nome_usuario=f"Aluno de demonstração {numero:02d}",
                        email_usuario=email,
                        senha_hash=HASH_DEMO_SEM_LOGIN,
                    )
                )
        for numero in range(1, 5):
            email = f"professor{numero:02d}@demo.invalid"
            if email not in emails_existentes:
                usuarios_novos.append(
                    Usuario(
                        perfil_id=perfis["professor"],
                        nome_usuario=f"Professor de demonstração {numero:02d}",
                        email_usuario=email,
                        senha_hash=HASH_DEMO_SEM_LOGIN,
                    )
                )
        session.add_all(usuarios_novos)
        session.flush()

        alunos = list(
            session.scalars(
                select(Usuario)
                .where(Usuario.perfil_id == perfis["aluno"])
                .order_by(Usuario.id_usuario)
            )
        )
        professores = list(
            session.scalars(
                select(Usuario)
                .where(Usuario.perfil_id == perfis["professor"])
                .order_by(Usuario.id_usuario)
            )
        )
        if not alunos or not professores:
            raise RuntimeError("Não foi possível preparar usuários de demonstração.")

        tags_existentes = set(session.scalars(select(Maquina.tag_maquina)))
        numero_maquina = 1
        while _count(session, Maquina) < MINIMO_POR_TABELA:
            tag = f"DEMO-{numero_maquina:02d}"
            if tag not in tags_existentes:
                session.add(
                    Maquina(
                        setor_id=setores[numero_maquina % len(setores)].id_setor,
                        tag_maquina=tag,
                        nome_maquina=f"Máquina de demonstração {numero_maquina:02d}",
                    )
                )
                tags_existentes.add(tag)
                session.flush()
            numero_maquina += 1
        maquinas = list(
            session.scalars(select(Maquina).order_by(Maquina.id_maquina))
        )

        nomes_itens = set(
            session.scalars(select(ItemAlmoxarifado.nome_ferramenta))
        )
        numero_item = 1
        while _count(session, ItemAlmoxarifado) < MINIMO_POR_TABELA:
            nome = f"Ferramenta de demonstração {numero_item:02d}"
            if nome not in nomes_itens:
                session.add(
                    ItemAlmoxarifado(
                        nome_ferramenta=nome,
                        dimensao_ferramenta="10 mm",
                        quantidade_atual=5 + numero_item,
                        estoque_minimo=3,
                        unidade_medida="UN",
                        localizacao_gaveta=f"A-{numero_item:02d}",
                    )
                )
                nomes_itens.add(nome)
                session.flush()
            numero_item += 1
        itens = list(
            session.scalars(
                select(ItemAlmoxarifado).order_by(ItemAlmoxarifado.id_ferramenta)
            )
        )

        _fill_to_20(
            session,
            SolicitacaoServico,
            lambda numero: SolicitacaoServico(
                maquina_id=maquinas[(numero - 1) % len(maquinas)].id_maquina,
                solicitante_id=alunos[(numero - 1) % len(alunos)].id_usuario,
                responsavel_id=alunos[(numero - 1) % len(alunos)].id_usuario,
                professor_validador_id=professores[
                    (numero - 1) % len(professores)
                ].id_usuario,
                descricao_problema=f"Solicitação de demonstração {numero:02d}.",
                prioridade_ss=("Baixa", "Média", "Alta")[(numero - 1) % 3],
                tipo_manutencao=("Corretiva", "Preventiva", "Preditiva")[
                    (numero - 1) % 3
                ],
                status=(
                    "Aberta",
                    "Em Análise",
                    "Aguardando Peças",
                    "Execução",
                    "Validação",
                    "Concluída",
                )[(numero - 1) % 6],
            ),
        )
        solicitacoes = list(
            session.scalars(
                select(SolicitacaoServico).order_by(SolicitacaoServico.id_ss)
            )
        )

        hoje = date.today()
        _fill_to_20(
            session,
            LogAuditoria,
            lambda numero: LogAuditoria(
                usuario_id=alunos[(numero - 1) % len(alunos)].id_usuario,
                acao=f"Ação demonstrativa {numero:02d}.",
            ),
        )
        _fill_to_20(
            session,
            AlertaEstoque,
            lambda numero: AlertaEstoque(
                item_id=itens[(numero - 1) % len(itens)].id_ferramenta,
                mensagem_alerta=f"Alerta demonstrativo de estoque {numero:02d}.",
                status=("Pendente", "Resolvido")[(numero - 1) % 2],
            ),
        )
        _fill_to_20(
            session,
            RegistroQuebra,
            lambda numero: RegistroQuebra(
                item_id=itens[(numero - 1) % len(itens)].id_ferramenta,
                usuario_id=alunos[(numero - 1) % len(alunos)].id_usuario,
                descricao_quebra=f"Registro demonstrativo de quebra {numero:02d}.",
            ),
        )
        _fill_to_20(
            session,
            OrdemServico,
            lambda numero: OrdemServico(
                solicitacao_id=solicitacoes[
                    (numero - 1) % len(solicitacoes)
                ].id_ss,
                maquina_id=maquinas[(numero - 1) % len(maquinas)].id_maquina,
                turma_id=turmas[(numero - 1) % len(turmas)].id_turma,
                tipo_manutencao=("Corretiva", "Preventiva", "Preditiva", "Melhoria")[
                    (numero - 1) % 4
                ],
                criticidade_os=("Baixa", "Média", "Alta", "Crítica")[
                    (numero - 1) % 4
                ],
                descricao_execucao=f"Execução demonstrativa {numero:02d}.",
                pecas_usadas="Ferramenta de demonstração",
                data_execucao=hoje - timedelta(days=numero),
                hora_inicio=time(8, 0),
                hora_fim=time(9, 0),
                quantidade_pessoas=(numero % 5) + 1,
            ),
        )
        _fill_to_20(
            session,
            SolicitacaoCompra,
            lambda numero: SolicitacaoCompra(
                solicitante_id=alunos[(numero - 1) % len(alunos)].id_usuario,
                professor_responsavel_id=professores[
                    (numero - 1) % len(professores)
                ].id_usuario,
                turma_id=turmas[(numero - 1) % len(turmas)].id_turma,
                maquina_id=maquinas[(numero - 1) % len(maquinas)].id_maquina,
                especificacao_tecnica=f"Material demonstrativo {numero:02d}.",
                quantidade_solicitacao=numero,
                justificativa_solicitacao=(
                    f"Reposição demonstrativa de material {numero:02d}."
                ),
                equipamento=maquinas[
                    (numero - 1) % len(maquinas)
                ].nome_maquina,
            ),
        )
        _fill_to_20(
            session,
            CalendarioPreventivo,
            lambda numero: CalendarioPreventivo(
                maquina_id=maquinas[(numero - 1) % len(maquinas)].id_maquina,
                turma_id=turmas[(numero - 1) % len(turmas)].id_turma,
                responsavel_id=professores[
                    (numero - 1) % len(professores)
                ].id_usuario,
                titulo_calendario=f"Inspeção preventiva {numero:02d}.",
                descricao_calendario="Atividade demonstrativa de manutenção.",
                frequencia_calendario=(
                    "Semanal",
                    "Quinzenal",
                    "Mensal",
                    "Semestral",
                    "Anual",
                )[(numero - 1) % 5],
                data_proxima_execucao=hoje + timedelta(days=numero * 7),
                status=("Agendada", "Em Execução", "Concluída", "Atrasada")[
                    (numero - 1) % 4
                ],
            ),
        )


if __name__ == "__main__":
    seed_demo_data()
    print("Carga demonstrativa concluída.")
