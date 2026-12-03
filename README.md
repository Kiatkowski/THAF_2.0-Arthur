# THAF — Gestão de oficina e manutenção

Aplicação web com API FastAPI para autenticação, máquinas, estoque,
solicitações de serviço e manutenção preventiva. O frontend e a API são servidos
pela mesma aplicação. O banco usa SQLAlchemy, com SQLite por padrão e suporte a
PostgreSQL via `DATABASE_URL`.

> O escopo implementado atualmente é oficina/manutenção. Monitoramento de
> reservatórios, sensores hidráulicos e telemetria não fazem parte desta versão.

## Requisitos

- Python 3.10 ou superior
- Windows, macOS ou Linux

## Instalação e execução

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python init_db.py

$env:JWT_SECRET_KEY = "<segredo-aleatorio-com-pelo-menos-32-caracteres>"
$env:BOOTSTRAP_TOKEN = "<token-aleatorio-para-criar-o-primeiro-coordenador>"
python -m uvicorn main:app --reload
```

### macOS ou Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python init_db.py

export JWT_SECRET_KEY="<segredo-aleatorio-com-pelo-menos-32-caracteres>"
export BOOTSTRAP_TOKEN="<token-aleatorio-para-criar-o-primeiro-coordenador>"
python -m uvicorn main:app --reload
```

Use segredos aleatórios e mantenha o mesmo `JWT_SECRET_KEY` entre reinicializações
do servidor. Não os inclua no código-fonte. O `BOOTSTRAP_TOKEN` é usado uma vez
para criar o primeiro coordenador. Após esse cadastro, pare o servidor, remova
essa variável de ambiente e inicie-o novamente, mantendo o `JWT_SECRET_KEY`.

Endereços locais:

- Interface web: <http://127.0.0.1:8000/>
- Documentação interativa da API: <http://127.0.0.1:8000/docs>
- Verificação de saúde: <http://127.0.0.1:8000/health>

## Interface

A interface adapta-se a desktop e dispositivos móveis e usa tons claros de
verde. Inclui painel com indicadores, navegação por módulos, busca, paginação,
filtros por status, perfil e intervalo de datas, nomes legíveis para registros
relacionados, formulários de criação/edição e ações conforme as permissões do
perfil autenticado.

O cadastro público cria contas de aluno. Para o primeiro acesso administrativo,
selecione **Configurar primeiro coordenador** na tela de login e informe o
`BOOTSTRAP_TOKEN` configurado no servidor.

## Autenticação e perfis

- `POST /api/v1/auth/bootstrap`: cria o primeiro coordenador.
- `POST /api/v1/auth/register`: cria uma conta de aluno.
- `POST /api/v1/auth/login`: autentica por e-mail e senha e retorna um JWT.
- `GET /api/v1/auth/me`: retorna o usuário autenticado.

Envie o token nas rotas protegidas pelo cabeçalho
`Authorization: Bearer <token>`. Os tokens expiram em 30 minutos. As senhas são
armazenadas com scrypt. As contas de demonstração geradas por `seed_data.py` não
podem fazer login.

Perfis disponíveis:

- `coordenador`: administra usuários e possui permissões amplas.
- `gestor`: administra recursos operacionais.
- `professor`: gerencia máquinas, estoque e solicitações relacionadas.
- `aluno`: pode abrir solicitações de serviço/compra e registrar quebras; suas
  consultas nesses recursos ficam limitadas aos próprios registros.

## Recursos da API

Todos os recursos exigem autenticação. As coleções oferecem paginação (`limit`
entre 1 e 100 e `offset`), busca textual (`q`) e filtros aplicáveis a cada
recurso: `status`, `profile_id`, `date_from` e `date_to` (datas no formato
`AAAA-MM-DD`). Por exemplo:

```text
/api/v1/maquinas?status=Operando&date_from=2026-01-01&date_to=2026-01-31
/api/v1/usuarios?profile_id=4&date_from=2026-01-01
```

Os recursos editáveis suportam `POST`, `PATCH /{id}` e `DELETE /{id}`, conforme
as permissões do perfil. Perfis, logs de auditoria e tentativas de acesso são
somente leitura; logs e tentativas de acesso ficam restritos a coordenadores e
gestores.

- `/api/v1/perfis`
- `/api/v1/turmas`
- `/api/v1/usuarios`
- `/api/v1/logs_auditoria`
- `/api/v1/tentativas_login`
- `/api/v1/setores`
- `/api/v1/maquinas`
- `/api/v1/itens_almoxarifado`
- `/api/v1/alertas_estoque`
- `/api/v1/registros_quebra`
- `/api/v1/solicitacoes_servico`
- `/api/v1/ordens_servico`
- `/api/v1/solicitacoes_compras`
- `/api/v1/calendario_preventivo`

Os campos são validados pela API; propriedades desconhecidas são rejeitadas. As
respostas de usuário não incluem o hash da senha. Violações de integridade do
banco retornam `409 Conflict`. Escritas, alterações e exclusões feitas pela API
geram registros de auditoria.

## Banco de dados e carga demonstrativa

O esquema é controlado pelo Alembic. `python init_db.py` aplica as migrações e
cadastra os quatro perfis padrão sem duplicá-los; a aplicação também inicializa
o esquema ao iniciar. Ao encontrar um banco legado sem histórico de migrações,
o inicializador valida as colunas, preserva os registros existentes, cria as
tabelas que faltam e registra a versão atual. Se detectar colunas ausentes,
interrompe a inicialização para evitar uma migração implícita insegura.

Antes de atualizar um banco já existente, crie uma cópia de segurança. Para
carregar dados demonstrativos, execute:

```powershell
python seed_data.py
```

A carga pode ser repetida sem duplicar os dados e insere ao menos 20 registros
demonstrativos por tabela.

Para usar PostgreSQL, defina `DATABASE_URL` antes de inicializar ou executar a
aplicação. Exemplo no PowerShell:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://usuario:senha@localhost:5432/thaf"
python init_db.py
python -m uvicorn main:app --reload
```

## Tentativas de acesso e backups

Cada tentativa de login — inclusive e-mails inexistentes e tentativas
bloqueadas — é registrada em `tentativas_login`. Após cinco falhas recentes, o
endereço IP ou e-mail fica temporariamente bloqueado por até 15 minutos. A API
responde `429 Too Many Requests` com o cabeçalho `Retry-After`. A tela de
auditoria de tentativas está disponível para coordenadores e gestores.

Crie um backup manual com:

```powershell
python backup_db.py
```

Por padrão, arquivos são gravados em `backups/` e mantidos por 30 dias. Ajuste
`BACKUP_DIR` e `BACKUP_RETENTION_DAYS`, ou informe `--directory` e
`--retention-days`. Para SQLite, o script usa a API de backup do próprio banco.
Para PostgreSQL, exige o executável `pg_dump` instalado e acessível no `PATH`.
Agende `python backup_db.py` no Agendador de Tarefas do Windows ou cron, conforme
a plataforma. Arquivos de backup ficam ignorados pelo Git.

## Testes e organização

Instale as dependências de desenvolvimento e execute a suíte automatizada:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

Os testes usam um banco SQLite temporário. A API está modularizada em
`thaf_api/` (autenticação, segurança, permissões, schemas, recursos e aplicação);
`main.py` permanece como ponto de entrada compatível com `uvicorn main:app`.

Configure `CORS_ORIGINS` com origens separadas por vírgula somente quando o
frontend for servido por uma origem diferente. Por padrão, CORS fica desativado.
