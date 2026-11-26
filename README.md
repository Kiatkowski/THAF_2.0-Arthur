# Banco de dados THAF

Esquema ORM em SQLAlchemy 2.x para autenticação, oficina, almoxarifado,
solicitações e manutenção preventiva.

## Inicialização

```powershell
python -m pip install -r requirements.txt
python init_db.py
```

Por padrão, o banco SQLite `thaf.db` é criado no diretório atual. A inicialização
cria as tabelas e cadastra, sem duplicar, os quatro perfis iniciais.

Para inserir pelo menos 20 registros demonstrativos em cada tabela, rode:

```powershell
python seed_data.py
```

Essa carga pode ser repetida sem duplicar os dados. `perfis` mantém os quatro
papéis válidos do sistema; as turmas incluem códigos como `MA-78`, `MM-76`,
`MM-77` e `MM-78`. As contas geradas não podem fazer login.

## Configuração

Defina `DATABASE_URL` para usar outro banco. Exemplo para PostgreSQL:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://usuario:senha@localhost:5432/thaf"
python init_db.py
```

Mantenha credenciais reais em variáveis de ambiente, nunca no código-fonte.
Os modelos e a sessão compartilhada estão em `models.py` e `database.py`.
