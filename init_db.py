from sqlalchemy import select

from database import SessionLocal, create_db
from models import Perfil


PERFIS_INICIAIS = {
    "coordenador": "Responsável pelo planejamento acadêmico e coordenação de cursos.",
    "gestor": "Responsável pela administração operacional e dos recursos da instituição.",
    "professor": "Responsável pelo ensino prático e validação das ordens de serviço.",
    "aluno": "Estudante responsável por atividades práticas e solicitações de manutenção.",
}


def initialize_database() -> None:
    create_db()
    with SessionLocal.begin() as session:
        perfis_existentes = set(session.scalars(select(Perfil.nome_perfil)))
        session.add_all(
            Perfil(nome_perfil=nome, descricao_perfil=descricao)
            for nome, descricao in PERFIS_INICIAIS.items()
            if nome not in perfis_existentes
        )


if __name__ == "__main__":
    initialize_database()
    print("Banco de dados inicializado.")
