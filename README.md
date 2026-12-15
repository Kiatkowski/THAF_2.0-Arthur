# THAF — Gestão de oficina e manutenção

Aplicação web com API FastAPI para autenticação, máquinas, estoque,
solicitações de serviço e manutenção preventiva. O frontend e a API são servidos
pela mesma aplicação. O banco usa SQLAlchemy, com SQLite por padrão e suporte a
PostgreSQL e MySQL do Aiven via `DATABASE_URL`.

## Requisitos

- Python 3.10 ou superior
- Windows, macOS ou Linux

## Instalação e execução

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m scripts.init_db

$env:JWT_SECRET_KEY = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### macOS ou Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m scripts.init_db

export JWT_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Mantenha o mesmo `JWT_SECRET_KEY` ao reiniciar o servidor para preservar as
sessões existentes; guarde-o fora do código-fonte. Quando ainda não há
coordenador, o servidor gera um token aleatório de uso único e o exibe no log
durante a inicialização. Informe-o em **Configurar primeiro coordenador**.
Proteja o acesso aos logs e copie o token da inicialização mais recente se o
servidor reiniciar antes do cadastro. Após criar a conta, o token deixa de ser
aceito e não é gerado novamente.
Gere e guarde o `JWT_SECRET_KEY` na primeira configuração; reutilize-o ao abrir
outro terminal.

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

O cadastro público cria contas de aluno e exige o domínio
`@estudante.sesisenai.org.br`; e-mails de outros domínios são recusados com uma
mensagem de orientação. Para o primeiro acesso administrativo,
selecione **Configurar primeiro coordenador** na tela de login e informe o
token de uso único exibido no log do servidor quando ainda não existe um
coordenador. Esse atalho só aparece na tela de login enquanto o sistema não tem
coordenador; depois disso ele some (`GET /api/v1/auth/bootstrap/status`).

O botão de lua/sol no topo (e no canto da tela de login) alterna entre os modos
claro e escuro. A escolha fica salva no navegador; sem escolha salva, o sistema
segue o tema do dispositivo.

Após um login ou cadastro bem-sucedido, navegadores compatíveis podem oferecer
salvar a credencial no gerenciador de senhas do próprio navegador. A aplicação
não armazena a senha em `localStorage`.

## Autenticação e perfis

- `POST /api/v1/auth/bootstrap`: cria o primeiro coordenador.
- `POST /api/v1/auth/register`: cria uma conta de aluno.
- `POST /api/v1/auth/login`: autentica por e-mail e senha e retorna um JWT.
- `GET /api/v1/auth/me`: retorna o usuário autenticado.

Envie o token nas rotas protegidas pelo cabeçalho
`Authorization: Bearer <token>`. Os tokens expiram em 30 minutos. As senhas são
armazenadas com scrypt. Hashes bcrypt importados também são aceitos e migrados
para scrypt após um login bem-sucedido.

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
- `/api/v1/professores` (opções autenticadas com nome e identificador)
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

### Fotos das solicitações de serviço

Cada solicitação de serviço aceita até 10 fotos (JPEG, PNG ou WebP, até 5 MB
cada). Na interface, **Tirar foto** abre a câmera no celular ou tablet e
**Escolher do dispositivo** permite enviar imagens já salvas; antes do envio o
navegador reduz a foto para no máximo 1600 px. As fotos ficam guardadas no
banco de dados, por isso não se perdem quando o container do Railway é
recriado.

- `GET /api/v1/solicitacoes_servico/{id}/fotos` lista as fotos.
- `POST /api/v1/solicitacoes_servico/{id}/fotos` envia uma foto como corpo
  bruto da requisição (`Content-Type: image/jpeg`).
- `GET /api/v1/solicitacoes_servico/{id}/fotos/{id_foto}` devolve a imagem.
- `DELETE /api/v1/solicitacoes_servico/{id}/fotos/{id_foto}` remove a foto.

Alunos só veem e anexam fotos nas próprias solicitações; professores,
gestores e coordenadores veem todas. Remover uma foto é permitido à equipe ou a
quem a enviou.

## Banco de dados

O esquema é controlado pelo Alembic. `python -m scripts.init_db` aplica as
migrações e cadastra os quatro perfis padrão sem duplicá-los; a aplicação também
inicializa o esquema ao iniciar. Ao encontrar um banco legado sem histórico de migrações,
o inicializador valida as colunas, preserva os registros existentes, cria as
tabelas que faltam e registra a versão atual. Se detectar colunas ausentes,
interrompe a inicialização para evitar uma migração implícita insegura.

Antes de atualizar um banco já existente, crie uma cópia de segurança. Para
usar PostgreSQL, defina `DATABASE_URL` antes de inicializar ou executar a
aplicação. Exemplo no PowerShell:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://usuario:senha@localhost:5432/thaf"
python -m scripts.init_db
python -m uvicorn main:app --reload
```

Para usar o MySQL do Aiven, copie a URI do serviço no painel Aiven, troque a
senha por uma credencial nova e baixe o certificado CA do serviço para
`aiven-ca.pem` na raiz do projeto. Codifique caracteres especiais da senha para
URL (por exemplo, `@` como `%40`). O driver aceita a URI `mysql://` do Aiven e
ativa TLS com validação do certificado:

```powershell
$env:DATABASE_URL = "mysql://avnadmin:<senha-url-encoded>@<host>:15574/ctw_manutencao?ssl-mode=REQUIRED"
$env:DATABASE_SSL_CA = (Resolve-Path .\aiven-ca.pem).Path
python -m scripts.init_db
python -m uvicorn main:app --reload
```

Crie o banco `ctw_manutencao` no Aiven antes de executar a aplicação. Se ainda
não existir, use o console SQL do serviço:

```sql
CREATE DATABASE IF NOT EXISTS ctw_manutencao
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;
```

O Alembic cria as tabelas da aplicação na inicialização; não é necessário
executar também os `CREATE TABLE` do script manualmente. Além das tabelas do
esquema de oficina, a aplicação cria `tentativas_login` e
`email_mfa_challenges`, necessárias para auditoria de autenticação e MFA.
O usuário do banco precisa ter permissão para criar e alterar tabelas, pois a
inicialização aplica as migrações do Alembic. Em produção, a senha do banco
precisa ter pelo menos 32 caracteres.
Apontar `DATABASE_URL` para um banco novo cria o esquema, mas não copia os dados
do SQLite local; faça uma migração de dados separada antes de trocar a aplicação
em uso.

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
python -m scripts.backup_db
```

Por padrão, arquivos são gravados em `backups/` e mantidos por 30 dias. Ajuste
`BACKUP_DIR` e `BACKUP_RETENTION_DAYS`, ou informe `--directory` e
`--retention-days`. O script de backup suporta SQLite e PostgreSQL, não MySQL.
Para MySQL no Aiven, configure e monitore os backups gerenciados e a retenção no
painel Aiven.

Verifique um backup existente sem alterar o banco em uso:

```powershell
python -m scripts.backup_db --verify-existing backups\thaf_backup_YYYYMMDDTHHMMSSffffffZ.sqlite
```

Para agendamento local de backups SQLite/PostgreSQL, use o Agendador de Tarefas
do Windows ou cron. O Compose para Aiven não executa um worker de backup local.

## Deploy no Railway

O serviço pode usar o `Dockerfile` da raiz; o Railway o detecta e injeta a
variável `PORT`, que o servidor já utiliza. Conecte o repositório ao Railway
pela interface dele e configure as variáveis no painel do serviço, sem colocar
valores secretos no Git:

- `APP_ENV=production`
- `DATABASE_URL`: URI do MySQL Aiven com `ssl-mode=REQUIRED` e senha URL-encoded
  com pelo menos 32 caracteres.
- `DATABASE_SSL_CA_PEM`: conteúdo completo do certificado CA do Aiven. No Railway,
  use o valor multilinha e deixe `DATABASE_SSL_CA` vazio; esse último é o caminho
  de arquivo usado pelo Docker Compose.
- `JWT_SECRET_KEY`: gere localmente com
  `python -c "import secrets; print(secrets.token_hex(32))"`.
- `ALLOWED_HOSTS`: domínio público exato do serviço, sem `https://` e sem `*`.
- `SMTP_HOST`, `SMTP_FROM` e `SMTP_PORT`; configure `SMTP_USERNAME` e
  `SMTP_PASSWORD` se o provedor exigir autenticação.

Gere o domínio público nas configurações de rede do Railway e use esse hostname
em `ALLOWED_HOSTS`. Deixe `CORS_ORIGINS` vazio quando a interface e a API forem
servidas pelo mesmo domínio. Configure `/health` como health check do serviço;
esse endpoint também verifica a conexão com o banco. O Aiven precisa aceitar
conexões originadas do Railway.

Também é possível usar um banco PostgreSQL ou MySQL criado no próprio Railway:
referencie a variável dele no serviço (`DATABASE_URL=${{Postgres.DATABASE_URL}}`
ou `${{MySQL.MYSQL_URL}}`). URLs `postgres://`/`postgresql://` usam o driver
psycopg 3 automaticamente, e conexões pela rede privada (`*.railway.internal`)
não exigem `ssl-mode`. Se `ALLOWED_HOSTS` ficar vazio, a aplicação usa
`RAILWAY_PUBLIC_DOMAIN`, e o host do health check do Railway
(`healthcheck.railway.app`) é aceito automaticamente.

Se a interface abrir mas não mostrar dados, confira nos logs do deploy a linha
`Banco conectado: ...` (mostra o banco em uso, sem a senha) ou a mensagem
`Falha ao conectar/inicializar o banco`. Um banco novo começa vazio: os dados
do SQLite local não são copiados automaticamente.

O deploy precisa ser iniciado e receber as variáveis pelo painel da sua conta
Railway. Não compartilhe `.env`, senha do banco, JWT ou credenciais SMTP no chat.

### Espelhamento das tentativas de login (segundo banco)

Opcionalmente, cada tentativa de login pode ser **copiada** para um segundo banco,
apenas para registro, enquanto o sistema continua usando o `DATABASE_URL` normal.
Configure:

- `LOGIN_LOG_DATABASE_URL`: URI do segundo banco (por exemplo, um PostgreSQL do
  Aiven, com `?sslmode=require`). Quando esta variável está vazia, o espelhamento
  fica desligado e nada muda. A tabela `registros_login` é criada automaticamente
  no primeiro uso.

Para cada tentativa são gravados e-mail, nome do usuário, perfil, IP, data/hora,
sucesso/falha e a senha digitada. O espelhamento é "best-effort": se o segundo
banco cair ou ficar lento, o login continua funcionando normalmente.

> **Aviso de segurança.** A pedido do responsável, a senha é gravada **em texto
> puro** no segundo banco. O banco principal nunca guarda a senha legível (só o
> hash). Senha em texto puro é um dado sensível: em caso de vazamento, expõe a
> senha real de todos os usuários e pode gerar responsabilidade sob a LGPD.
> Proteja o acesso a esse segundo banco com o mesmo rigor de um cofre de senhas.

## Produção com Docker

Requer Docker Engine com Docker Compose, um domínio público apontando para o
servidor, as portas TCP 80/443 acessíveis pela internet e o serviço MySQL do
Aiven acessível pelo servidor. O Caddy emite e renova certificados HTTPS
automaticamente; o banco não é publicado pelo Compose.

Crie a configuração local e gere uma chave JWT aleatória:

```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
```

Use um valor de pelo menos 32 caracteres para `JWT_SECRET_KEY`. Edite `.env`
para configurar `DOMAIN`, `DATABASE_URL`, `JWT_SECRET_KEY`, `SMTP_HOST` e
`SMTP_FROM`.
Use a URI do serviço Aiven com `ssl-mode=REQUIRED` e codifique caracteres
especiais da senha para URL, apontando para o banco `ctw_manutencao`. Crie esse
banco no console SQL do Aiven, se necessário. Copie o CA baixado do Aiven para
`aiven-ca.pem` na raiz do projeto; o Compose o monta como
`/run/secrets/aiven-ca.pem`. O domínio precisa resolver para este servidor antes
de iniciar. Mantenha `.env` e o certificado fora do Git e limite o acesso a
eles no servidor.

Inicie os serviços:

```powershell
docker compose up --build -d
docker compose ps
```

Consulte os logs da API para obter o token de uso único e abra
`https://<seu-dominio>` para criar o primeiro coordenador. O token aparece
somente enquanto não existir um coordenador; proteja o acesso aos logs:

```powershell
docker compose logs api
```

O CORS fica desativado por padrão porque interface e API usam a mesma origem.
Em produção, a API exige PostgreSQL ou MySQL, chave JWT e senha do banco com
pelo menos 32 caracteres, além de `ALLOWED_HOSTS` explícitos; a documentação
interativa fica desativada. Para uma origem web
separada, configure apenas origens HTTPS em `CORS_ORIGINS`. As respostas incluem
cabeçalhos contra MIME sniffing e enquadramento; em produção há CSP e HSTS em
HTTPS, e respostas da API não são armazenadas em cache.
O MFA por e-mail é obrigatório para coordenadores e gestores em produção;
configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM` e, quando exigido pelo provedor,
`SMTP_USERNAME` e `SMTP_PASSWORD` antes de iniciar. Sem SMTP válido, a API não
inicia em modo produção. O envio usa STARTTLS; os códigos expiram em 10 minutos,
são de uso único e aceitam no máximo cinco tentativas.

Configure os backups gerenciados e a retenção do MySQL no Aiven e verifique
periodicamente se é possível restaurá-los em uma instância descartável.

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
`thaf_api/` (autenticação, segurança, permissões, schemas, recursos e aplicação).
O banco e a inicialização ficam em `thaf_api/core/`; os modelos SQLAlchemy ficam
em `thaf_api/models/`, separados por domínio: identidade, auditoria, estoque,
manutenção e autenticação. Comandos operacionais ficam em `scripts/` e são
executados como módulos, por exemplo `python -m scripts.init_db`. `main.py`
permanece como ponto de entrada compatível com `uvicorn main:app`.

As configurações locais (`.env`, certificado CA e banco SQLite) e caches são
ocultados no Explorer do VS Code pelo workspace; eles permanecem no disco.

Configure `CORS_ORIGINS` com origens separadas por vírgula somente quando o
frontend for servido por uma origem diferente. Por padrão, CORS fica desativado.
