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

$env:JWT_SECRET_KEY = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
$env:BOOTSTRAP_TOKEN = [guid]::NewGuid().ToString("N")
Write-Host "Token para criar o primeiro coordenador: $env:BOOTSTRAP_TOKEN"
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### macOS ou Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python init_db.py

export JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export BOOTSTRAP_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
printf 'Token para criar o primeiro coordenador: %s\n' "$BOOTSTRAP_TOKEN"
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Mantenha o mesmo `JWT_SECRET_KEY` ao reiniciar o servidor para preservar as
sessões existentes; guarde-o fora do código-fonte. Copie o `BOOTSTRAP_TOKEN`
exibido no terminal e informe-o em **Configurar primeiro coordenador**. Após
criar essa conta, o bootstrap não pode ser usado novamente. Para removê-lo,
pare o servidor com `Ctrl+C` e execute `Remove-Item Env:BOOTSTRAP_TOKEN` no
PowerShell ou `unset BOOTSTRAP_TOKEN` no macOS/Linux; depois, inicie o servidor
novamente mantendo o mesmo `JWT_SECRET_KEY`.
As linhas que geram os segredos criam valores novos: use-as na primeira
configuração e reutilize o `JWT_SECRET_KEY` guardado ao abrir outro terminal.

Deixe o terminal aberto enquanto usa a aplicação. O servidor informa que está
pronto com uma mensagem semelhante a
`Uvicorn running on http://127.0.0.1:8000`.

Endereços locais:

- Interface web: <http://127.0.0.1:8000/>
- Documentação interativa da API: <http://127.0.0.1:8000/docs>
- Verificação de saúde: <http://127.0.0.1:8000/health>

Se a porta 8000 já estiver ocupada, não inicie uma segunda instância. No
PowerShell, verifique o processo que está escutando:

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen
```

Se o THAF já estiver rodando, abra a interface no navegador. Caso contrário,
escolha outra porta, por exemplo `--port 8001`, e use o endereço correspondente.

## Interface

A interface adapta-se a desktop e dispositivos móveis e usa tons claros de
verde. Inclui painel com indicadores, navegação por módulos, busca, paginação,
filtros por status, perfil e intervalo de datas, nomes legíveis para registros
relacionados, formulários de criação/edição e ações conforme as permissões do
perfil autenticado. Os indicadores do painel são agregados no banco e não ficam
limitados aos itens da página atual.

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
O cadastro público aceita até 20 contas por endereço IP por hora; o limite usa
os registros de auditoria existentes.

Crie um backup manual com:

```powershell
python backup_db.py
```

Por padrão, arquivos são gravados em `backups/` e mantidos por 30 dias. Ajuste
`BACKUP_DIR` e `BACKUP_RETENTION_DAYS`, ou informe `--directory` e
`--retention-days`. Para SQLite, o script usa a API de backup do próprio banco.
Cada backup SQLite é validado e restaurado em um arquivo temporário isolado antes
de ser mantido. Para PostgreSQL, exige `pg_dump` e `pg_restore` no `PATH`; o
arquivo customizado é verificado com `pg_restore --list`.

Verifique um backup existente sem alterar o banco em uso:

```powershell
python backup_db.py --verify-existing backups\thaf_backup_YYYYMMDDTHHMMSSffffffZ.sqlite
```

Para agendamento local, use o Agendador de Tarefas do Windows ou cron. No Docker,
um serviço separado executa o backup imediatamente após a API ficar saudável e
repete a cada seis horas. O intervalo e a retenção podem ser configurados por
`BACKUP_INTERVAL_HOURS` e `BACKUP_RETENTION_DAYS`. Os backups ficam no diretório
persistente do Docker. Liste-os com `docker compose exec backup ls -lh /backups`;
use `docker compose cp backup:/backups ./backups` para copiá-los para o host.

## Produção com Docker

Requer Docker Engine com Docker Compose, um domínio público apontando para o
servidor e as portas TCP 80/443 acessíveis pela internet. O Caddy emite e renova
certificados HTTPS automaticamente; a API e o PostgreSQL não são publicados
diretamente no host.

Crie a configuração local e gere valores aleatórios separados para a senha do
PostgreSQL, a chave JWT e o token inicial:

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Execute o comando três vezes e use um resultado diferente em cada variável.
Edite `.env`: defina `DOMAIN`, `POSTGRES_PASSWORD`, `JWT_SECRET_KEY` e
`BOOTSTRAP_TOKEN`. Use valores hexadecimais gerados independentemente para
evitar caracteres que precisariam ser escapados na URL do PostgreSQL. O domínio
precisa resolver para este servidor antes de iniciar. Mantenha `.env` fora do
Git e limite o acesso a ele no servidor.

Inicie os serviços:

```powershell
docker compose up --build -d
docker compose ps
```

Abra `https://<seu-dominio>` e informe o `BOOTSTRAP_TOKEN` para criar o primeiro
coordenador. Depois, remova esse token do `.env` e recrie somente a API:

```powershell
docker compose up -d --force-recreate api
```

O CORS fica desativado por padrão porque interface e API usam a mesma origem.
Em produção, a API exige PostgreSQL, chave JWT de pelo menos 32 caracteres e
senha do banco também com pelo menos 32 caracteres, além de `ALLOWED_HOSTS`
explícitos; a documentação interativa fica desativada. Para uma origem web
separada, configure apenas origens HTTPS em `CORS_ORIGINS`. As respostas incluem
cabeçalhos contra MIME sniffing e enquadramento; em produção há CSP e HSTS em
HTTPS, e respostas da API não são armazenadas em cache.
O MFA por e-mail é obrigatório para coordenadores e gestores em produção;
configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM` e, quando exigido pelo provedor,
`SMTP_USERNAME` e `SMTP_PASSWORD` antes de iniciar. Sem SMTP válido, a API não
inicia em modo produção. O envio usa STARTTLS; os códigos expiram em 10 minutos,
são de uso único e aceitam no máximo cinco tentativas.

O worker grava backups verificados a cada seis horas e mantém os últimos 30
dias. Confira os registros com `docker compose logs backup`. Para validar um
arquivo existente, use `docker compose exec backup python backup_db.py --verify-existing /backups/ARQUIVO.dump`.
A validação PostgreSQL inspeciona o arquivo com `pg_restore`; teste restaurações
reais periodicamente em um banco descartável, nunca diretamente sobre o banco
de produção.

O envio externo está preparado para S3 e serviços compatíveis, mas desativado
até `BACKUP_S3_BUCKET` ser definido. Os arquivos só são enviados depois da
verificação e usam criptografia de servidor AES256; endpoints personalizados
precisam usar HTTPS. Configure as credenciais localmente pela cadeia AWS padrão
(preferencialmente role de workload ou secret manager); não as coloque no Git.
A retenção remota precisa ser configurada por política no bucket; o prazo do
worker vale para o volume local. Como ainda não há provedor, nenhum backup é
enviado externamente.

`docker compose down` mantém os volumes de dados. Não use `docker compose down -v`
salvo se quiser apagar permanentemente o banco, os backups e os certificados
locais.

## Testes e organização

Instale as dependências de desenvolvimento e execute a suíte automatizada:

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest
```

Os testes usam um banco SQLite temporário. O workflow do GitHub valida as
migrações em PostgreSQL, testa a restauração de um backup PostgreSQL descartável,
executa os testes e audita as dependências. A API está modularizada em
`thaf_api/` (autenticação, segurança, permissões, schemas, recursos e aplicação);
`main.py` permanece como ponto de entrada compatível com `uvicorn main:app`.

Configure `CORS_ORIGINS` com origens separadas por vírgula somente quando o
frontend for servido por uma origem diferente. Por padrão, CORS fica desativado.
