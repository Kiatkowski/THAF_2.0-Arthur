const API_ROOT = "/api/v1";
const TOKEN_KEY = "thaf_token";
const PAGE_SIZE = 20;
const STUDENT_EMAIL_DOMAIN = "estudante.sesisenai.org.br";
const STUDENT_EMAIL_ERROR = `Apenas perfis do SENAI podem acessar. Use um e-mail @${STUDENT_EMAIL_DOMAIN}.`;
const BRAZIL_TIME_ZONE = "America/Sao_Paulo";
const valueDescriptions = {
  prioridade_ss: {
    Baixa: "Pode ser planejada sem impacto imediato na operação.",
    "Média": "Requer atenção, mas permite planejamento do atendimento.",
    Alta: "Afeta a operação e exige atendimento prioritário.",
  },
  tipo_manutencao: {
    Corretiva: "Corrige uma falha que já ocorreu.",
    Preventiva: "Atividade programada para reduzir a chance de falhas.",
    Preditiva: "Intervenção definida pelo monitoramento da condição do equipamento.",
  },
};

const resources = {
  turmas: {
    title: "Turmas",
    singular: "turma",
    description: "Organize as turmas e seus períodos.",
    icon: "▦",
    id: "id_turma",
    primary: "codigo_turma",
    columns: ["codigo_turma", "periodo_turma"],
    fields: [
      { name: "codigo_turma", label: "Código da turma", required: true, maxLength: 20 },
      { name: "periodo_turma", label: "Período", required: true, maxLength: 20 },
    ],
  },
  usuarios: {
    title: "Usuários",
    singular: "usuário",
    description: "Contas, perfis de acesso e vínculo com turmas.",
    icon: "♙",
    id: "id_usuario",
    primary: "nome_usuario",
    columns: ["nome_usuario", "email_usuario", "perfil_id", "turma_id", "criado_em"],
    dateField: "criado_em",
    fields: [
      { name: "nome_usuario", label: "Nome completo", required: true, maxLength: 100 },
      { name: "email_usuario", label: "E-mail", type: "email", required: true, maxLength: 100, hint: "Para perfil de aluno, use somente @estudante.sesisenai.org.br." },
      { name: "senha", label: "Senha", type: "password", required: true, minLength: 12, editOptional: true, hint: "Na edição, deixe em branco para manter a senha atual." },
      { name: "perfil_id", label: "Perfil", ref: "perfis", refValue: "id_perfil", refLabel: "nome_perfil", required: true },
      { name: "turma_id", label: "Turma", ref: "turmas", refValue: "id_turma", refLabel: "codigo_turma", nullable: true },
    ],
  },
  logs_auditoria: {
    title: "Auditoria",
    singular: "registro de auditoria",
    description: "Histórico de alterações realizadas pela API.",
    icon: "◷",
    id: "id",
    primary: "acao",
    columns: ["id", "usuario_id", "acao", "endereco_ip", "criado_em"],
    dateField: "criado_em",
    fields: [
      { name: "usuario_id", label: "Usuário", ref: "usuarios", refValue: "id_usuario", refLabel: "nome_usuario" },
    ],
    readonly: true,
  },
  tentativas_login: {
    title: "Tentativas de acesso",
    singular: "tentativa de acesso",
    description: "Auditoria de acessos válidos, falhos e bloqueados.",
    icon: "◷",
    id: "id",
    primary: "criado_em",
    columns: ["usuario_id", "endereco_ip", "sucesso", "criado_em"],
    fields: [
      { name: "usuario_id", label: "Usuário", ref: "usuarios", refValue: "id_usuario", refLabel: "nome_usuario", nullable: true },
    ],
    dateField: "criado_em",
    readonly: true,
  },
  setores: {
    title: "Setores",
    singular: "setor",
    description: "Setores e áreas da oficina.",
    icon: "⌂",
    id: "id_setor",
    primary: "nome_setor",
    columns: ["nome_setor", "descricao_setor"],
    fields: [
      { name: "nome_setor", label: "Nome do setor", required: true, maxLength: 50 },
      { name: "descricao_setor", label: "Descrição", type: "textarea", nullable: true },
    ],
  },
  maquinas: {
    title: "Máquinas",
    singular: "máquina",
    description: "Equipamentos, identificação e datas de manutenção.",
    icon: "⚙",
    id: "id_maquina",
    primary: "tag_maquina",
    columns: ["tag_maquina", "nome_maquina", "setor_id", "ultima_manutencao"],
    dateField: "ultima_manutencao",
    fieldLabels: { ultima_manutencao: "Data da última manutenção" },
    fields: [
      { name: "tag_maquina", label: "TAG", required: true, maxLength: 20 },
      { name: "nome_maquina", label: "Nome da máquina", required: true, maxLength: 100 },
      { name: "setor_id", label: "Setor", ref: "setores", refValue: "id_setor", refLabel: "nome_setor", required: true },
    ],
  },
  itens_almoxarifado: {
    title: "Almoxarifado",
    singular: "item de estoque",
    description: "Ferramentas, quantidades e níveis mínimos.",
    icon: "▤",
    id: "id_ferramenta",
    primary: "nome_ferramenta",
    columns: ["nome_ferramenta", "quantidade_atual", "estoque_minimo", "localizacao_gaveta"],
    fields: [
      { name: "nome_ferramenta", label: "Item", required: true, maxLength: 100 },
      { name: "dimensao_ferramenta", label: "Dimensão", maxLength: 50, nullable: true },
      { name: "quantidade_atual", label: "Quantidade atual", type: "number", min: 0, required: true },
      { name: "estoque_minimo", label: "Estoque mínimo", type: "number", min: 0, required: true },
      { name: "unidade_medida", label: "Unidade", maxLength: 10, nullable: true, defaultValue: "UN" },
      { name: "localizacao_gaveta", label: "Localização", maxLength: 50, nullable: true },
    ],
  },
  alertas_estoque: {
    title: "Alertas de estoque",
    singular: "alerta de estoque",
    description: "Acompanhe itens que precisam de atenção.",
    icon: "◉",
    id: "id_alerta",
    primary: "mensagem_alerta",
    columns: ["item_id", "mensagem_alerta", "criado_em"],
    dateField: "criado_em",
    fields: [
      { name: "item_id", label: "Item", ref: "itens_almoxarifado", refValue: "id_ferramenta", refLabel: "nome_ferramenta", required: true },
      { name: "mensagem_alerta", label: "Mensagem", required: true, maxLength: 255 },
    ],
  },
  registros_quebra: {
    title: "Registros de quebra",
    singular: "registro de quebra",
    description: "Registre avarias e acompanhe evidências.",
    icon: "◇",
    id: "id_quebra",
    primary: "descricao_quebra",
    columns: ["item_id", "usuario_id", "descricao_quebra", "foto_url", "criado_em"],
    dateField: "criado_em",
    fields: [
      { name: "item_id", label: "Item", ref: "itens_almoxarifado", refValue: "id_ferramenta", refLabel: "nome_ferramenta", required: true },
      { name: "usuario_id", label: "Usuário", ref: "usuarios", refValue: "id_usuario", refLabel: "nome_usuario", owner: true },
      { name: "descricao_quebra", label: "Descrição da ocorrência", type: "textarea", required: true },
      { name: "foto_url", label: "Link da foto", type: "url", maxLength: 255, nullable: true },
    ],
  },
  solicitacoes_servico: {
    title: "Solicitações de serviço",
    singular: "solicitação de serviço",
    description: "Abertura e acompanhamento de serviços de manutenção.",
    icon: "☷",
    id: "id_ss",
    primary: "descricao_problema",
    columns: ["maquina_id", "descricao_problema", "prioridade_ss", "tipo_manutencao", "criado_em"],
    dateField: "criado_em",
    fields: [
      { name: "maquina_id", label: "Máquina", ref: "maquinas", refValue: "id_maquina", refLabel: "nome_maquina", required: true },
      { name: "solicitante_id", label: "Solicitante", ref: "usuarios", refValue: "id_usuario", refLabel: "nome_usuario", owner: true },
      { name: "responsavel_id", label: "Responsável", ref: "usuarios", refValue: "id_usuario", refLabel: "nome_usuario", nullable: true },
      { name: "professor_validador_id", label: "Professor validador", ref: "usuarios", refRole: "professor", refValue: "id_usuario", refLabel: "nome_usuario", nullable: true },
      { name: "descricao_problema", label: "Descrição do problema", type: "textarea", required: true },
      { name: "prioridade_ss", label: "Prioridade", type: "select", options: ["Baixa", "Média", "Alta"], descriptions: valueDescriptions.prioridade_ss, required: true, defaultValue: "Média" },
      { name: "tipo_manutencao", label: "Tipo de manutenção", type: "select", options: ["Corretiva", "Preventiva", "Preditiva"], descriptions: valueDescriptions.tipo_manutencao, required: true, defaultValue: "Corretiva" },
    ],
  },
  ordens_servico: {
    title: "Ordens de serviço",
    singular: "ordem de serviço",
    description: "Registre execução, equipe, peças e duração dos serviços.",
    icon: "▣",
    id: "id_os",
    primary: "descricao_execucao",
    columns: ["solicitacao_id", "maquina_id", "criticidade_os", "data_execucao", "quantidade_pessoas"],
    dateField: "data_execucao",
    fields: [
      { name: "solicitacao_id", label: "Solicitação", ref: "solicitacoes_servico", refValue: "id_ss", refLabel: "descricao_problema", required: true },
      { name: "maquina_id", label: "Máquina", ref: "maquinas", refValue: "id_maquina", refLabel: "nome_maquina", required: true },
      { name: "turma_id", label: "Turma", ref: "turmas", refValue: "id_turma", refLabel: "codigo_turma", nullable: true },
      { name: "tipo_manutencao", label: "Tipo de manutenção", type: "select", options: ["Corretiva", "Preventiva", "Preditiva", "Melhoria"], required: true },
      { name: "criticidade_os", label: "Criticidade", type: "select", options: ["Baixa", "Média", "Alta", "Crítica"], required: true },
      { name: "descricao_execucao", label: "Descrição da execução", type: "textarea", required: true },
      { name: "pecas_usadas", label: "Peças utilizadas", type: "textarea", nullable: true },
      { name: "data_execucao", label: "Data de execução", type: "date", required: true },
      { name: "hora_inicio", label: "Hora de início", type: "time", required: true },
      { name: "hora_fim", label: "Hora de término", type: "time", required: true },
      { name: "quantidade_pessoas", label: "Pessoas na equipe", type: "number", min: 1, required: true, defaultValue: 1 },
    ],
  },
  solicitacoes_compras: {
    title: "Solicitações de compra",
    singular: "solicitação de compra",
    description: "Materiais e equipamentos solicitados para a operação.",
    icon: "＋",
    id: "id_solicitacao",
    primary: "especificacao_tecnica",
    columns: ["especificacao_tecnica", "professor_responsavel_id", "quantidade_solicitacao", "criado_em"],
    dateField: "criado_em",
    fields: [
      { name: "solicitante_id", label: "Solicitante", ref: "usuarios", refValue: "id_usuario", refLabel: "nome_usuario", owner: true },
      { name: "professor_responsavel_id", label: "Professor responsável", ref: "usuarios", refRole: "professor", refValue: "id_usuario", refLabel: "nome_usuario", required: true },
      { name: "turma_id", label: "Turma", ref: "turmas", refValue: "id_turma", refLabel: "codigo_turma", nullable: true },
      { name: "maquina_id", label: "Máquina", ref: "maquinas", refValue: "id_maquina", refLabel: "nome_maquina", nullable: true },
      { name: "especificacao_tecnica", label: "Especificação técnica", type: "textarea", required: true },
      { name: "quantidade_solicitacao", label: "Quantidade", type: "number", min: 1, required: true, defaultValue: 1 },
      { name: "justificativa_solicitacao", label: "Justificativa", type: "textarea", required: true },
      { name: "patrimonio", label: "Patrimônio", maxLength: 50, nullable: true },
      { name: "equipamento", label: "Equipamento", maxLength: 100, nullable: true },
      { name: "conjunto_mecanico", label: "Conjunto mecânico", maxLength: 100, nullable: true },
      { name: "arquivos", label: "Link de arquivo", type: "url", maxLength: 255, nullable: true },
    ],
  },
  calendario_preventivo: {
    title: "Calendário preventivo",
    singular: "atividade preventiva",
    description: "Planeje e acompanhe manutenções preventivas.",
    icon: "▧",
    id: "id_calendario",
    primary: "titulo_calendario",
    columns: ["titulo_calendario", "maquina_id", "frequencia_calendario", "data_proxima_execucao"],
    dateField: "data_proxima_execucao",
    fields: [
      { name: "maquina_id", label: "Máquina", ref: "maquinas", refValue: "id_maquina", refLabel: "nome_maquina", required: true },
      { name: "turma_id", label: "Turma", ref: "turmas", refValue: "id_turma", refLabel: "codigo_turma", nullable: true },
      { name: "responsavel_id", label: "Responsável", ref: "usuarios", refValue: "id_usuario", refLabel: "nome_usuario", nullable: true },
      { name: "titulo_calendario", label: "Atividade", required: true, maxLength: 100 },
      { name: "descricao_calendario", label: "Descrição", type: "textarea", nullable: true },
      { name: "frequencia_calendario", label: "Frequência", type: "select", options: ["Diária", "Semanal", "Quinzenal", "Mensal", "Semestral", "Anual"], required: true },
      { name: "data_proxima_execucao", label: "Próxima execução", type: "date", required: true },
    ],
  },
  perfis: {
    title: "Perfis de acesso",
    singular: "perfil",
    description: "Papéis disponíveis no sistema.",
    icon: "♧",
    id: "id_perfil",
    primary: "nome_perfil",
    columns: ["nome_perfil", "descricao_perfil"],
    fields: [],
    readonly: true,
  },
};

const writeRoles = {
  turmas: ["coordenador"],
  usuarios: ["coordenador"],
  setores: ["coordenador", "gestor"],
  maquinas: ["coordenador", "gestor", "professor"],
  itens_almoxarifado: ["coordenador", "gestor", "professor"],
  alertas_estoque: ["coordenador", "gestor"],
  registros_quebra: ["coordenador", "gestor", "professor", "aluno"],
  solicitacoes_servico: ["coordenador", "gestor", "professor", "aluno"],
  ordens_servico: ["coordenador", "gestor", "professor"],
  solicitacoes_compras: ["coordenador", "gestor", "professor", "aluno"],
  calendario_preventivo: ["coordenador", "gestor", "professor"],
};

const studentCreateOnly = new Set([
  "registros_quebra",
  "solicitacoes_servico",
  "solicitacoes_compras",
]);

let accessToken = sessionStorage.getItem(TOKEN_KEY);
let currentUser = null;
let currentResource = null;
let currentOffset = 0;
let currentQuery = "";
let currentFilters = {};
let currentSort = null;
let currentFieldFilter = null;
let authMode = "login";
let pendingMfaChallenge = null;
let searchTimer = null;
const today = new Date();
let calendarMonth = new Date(today.getFullYear(), today.getMonth(), 1);
let calendarRenderSequence = 0;

const authScreen = document.querySelector("#auth-screen");
const appScreen = document.querySelector("#app-screen");
const authForm = document.querySelector("#auth-form");
const authFields = document.querySelector("#auth-fields");
const pageContent = document.querySelector("#page-content");

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function readableError(payload, fallback) {
  if (!payload || !payload.detail) return fallback;
  if (typeof payload.detail === "string") return payload.detail;
  if (Array.isArray(payload.detail)) {
    return payload.detail
      .map((item) => {
        const field = Array.isArray(item.loc) ? item.loc.at(-1) : "";
        return `${field ? `${field}: ` : ""}${item.msg || "Valor inválido"}`;
      })
      .join(" · ");
  }
  return fallback;
}

async function request(path, options = {}) {
  const headers = { Accept: "application/json", ...(options.headers || {}) };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  if (options.auth !== false && accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }
  let response;
  try {
    response = await fetch(`${API_ROOT}${path}`, {
      ...options,
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new Error("Não foi possível conectar à API. Verifique se o servidor está ativo.");
  }

  const payload = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    const error = new Error(readableError(payload, `Erro HTTP ${response.status}`));
    error.status = response.status;
    if (response.status === 401 && accessToken) {
      clearSession();
      showAuth();
      showToast("Sua sessão expirou. Entre novamente.", true);
    }
    throw error;
  }
  return payload;
}

function showToast(message, isError = false) {
  const region = document.querySelector("#toast-region");
  const toast = document.createElement("div");
  toast.className = `toast${isError ? " error" : ""}`;
  toast.textContent = message;
  region.append(toast);
  window.setTimeout(() => toast.remove(), 4200);
}

async function saveBrowserCredentials(email, password) {
  if (!window.PasswordCredential || !navigator.credentials?.store) return;
  try {
    await navigator.credentials.store(
      new window.PasswordCredential({ id: email, password }),
    );
  } catch (error) {
    showToast(
      `Não foi possível salvar as credenciais no navegador: ${error.message}`,
      true,
    );
  }
}

let bootstrapAvailable = false;

async function checkBootstrapAvailable() {
  try {
    const status = await request("/auth/bootstrap/status", { auth: false });
    bootstrapAvailable = Boolean(status?.disponivel);
  } catch {
    bootstrapAvailable = false;
  }
  updateBootstrapToggle();
}

function updateBootstrapToggle() {
  // O atalho só aparece enquanto o sistema ainda não tem coordenador.
  const visible = bootstrapAvailable || authMode === "bootstrap" || authMode === "mfa";
  document.querySelector("#bootstrap-toggle").classList.toggle("is-hidden", !visible);
}

function setAuthMode(mode) {
  authMode = mode;
  const isBootstrap = mode === "bootstrap";
  const isMfa = mode === "mfa";
  if (!isMfa) pendingMfaChallenge = null;
  document.querySelector("#auth-tabs").classList.toggle("is-hidden", isBootstrap || isMfa);
  document.querySelector("#bootstrap-toggle").textContent = isBootstrap
    ? "Voltar para entrar"
    : isMfa ? "Voltar para entrar" : "Configurar primeiro coordenador";
  updateBootstrapToggle();
  document.querySelectorAll(".auth-tab").forEach((tab) => {
    tab.classList.toggle("is-active", tab.dataset.authMode === mode);
  });

  const fields = {
    login: [
      { name: "email", label: "E-mail", type: "email", placeholder: "voce@empresa.com", required: true, autocomplete: "username" },
      { name: "senha", label: "Senha", type: "password", placeholder: "Sua senha", required: true, autocomplete: "current-password" },
    ],
    register: [
      { name: "nome_usuario", label: "Nome completo", type: "text", placeholder: "Seu nome", required: true, maxLength: 100 },
      { name: "email_usuario", label: "E-mail", type: "email", placeholder: `voce@${STUDENT_EMAIL_DOMAIN}`, required: true, maxLength: 100, autocomplete: "username", studentDomain: true, hint: `Alunos: use somente @${STUDENT_EMAIL_DOMAIN}.` },
      { name: "senha", label: "Senha", type: "password", placeholder: "Mínimo de 12 caracteres", required: true, minLength: 12, autocomplete: "new-password" },
      { name: "turma_id", label: "Turma (opcional)", type: "select", placeholder: "Selecione sua turma", hint: "Escolha na lista. Se sua turma não aparecer, fale com a coordenação." },
    ],
    bootstrap: [
      { name: "token", label: "Token de configuração", type: "password", placeholder: "Token exibido no log do servidor", required: true },
      { name: "nome_usuario", label: "Nome do coordenador", type: "text", placeholder: "Seu nome", required: true, maxLength: 100 },
      { name: "email_usuario", label: "E-mail", type: "email", placeholder: "voce@empresa.com", required: true, maxLength: 100 },
      { name: "senha", label: "Senha", type: "password", placeholder: "Mínimo de 12 caracteres", required: true, minLength: 12 },
    ],
    mfa: [
      { name: "code", label: "Código de verificação", type: "text", placeholder: "Código de 6 dígitos", required: true, maxLength: 6, autocomplete: "one-time-code" },
    ],
  }[mode];

  document.querySelector("#auth-title").textContent = isBootstrap
    ? "Criar coordenador"
    : isMfa ? "Confirme sua identidade"
      : mode === "register" ? "Crie sua conta" : "Acesse sua conta";
  document.querySelector("#auth-description").textContent = isBootstrap
    ? "Configure o primeiro acesso administrativo do sistema."
    : isMfa
      ? "Informe o código enviado ao e-mail da sua conta. Ele expira em 10 minutos."
      : mode === "register"
      ? "O cadastro público cria uma conta de aluno."
      : "Entre para continuar no seu espaço de trabalho.";
  document.querySelector("#auth-submit").textContent = isBootstrap
    ? "Criar coordenador"
    : isMfa ? "Verificar código"
      : mode === "register" ? "Criar conta" : "Entrar";
  document.querySelector("#auth-error").textContent = "";
  authFields.innerHTML = fields.map((field) => field.type === "select" ? `
    <label class="field">
      <span class="field-label">${escapeHtml(field.label)}</span>
      <select class="select" name="${escapeHtml(field.name)}" ${field.required ? "required" : ""} data-turma-select="true" disabled>
        <option value="">Carregando turmas...</option>
      </select>
      ${field.hint ? `<span class="field-hint">${escapeHtml(field.hint)}</span>` : ""}
    </label>
  ` : `
    <label class="field">
      <span class="field-label">${escapeHtml(field.label)}</span>
      <input class="input" name="${escapeHtml(field.name)}" type="${escapeHtml(field.type)}"
        ${field.placeholder ? `placeholder="${escapeHtml(field.placeholder)}"` : ""}
        ${field.required ? "required" : ""}
        ${field.maxLength ? `maxlength="${field.maxLength}"` : ""}
        ${field.minLength ? `minlength="${field.minLength}"` : ""}
        ${field.autocomplete ? `autocomplete="${escapeHtml(field.autocomplete)}"` : ""}
        ${field.studentDomain ? 'data-student-domain="true"' : ""}
      >
      ${field.hint ? `<span class="field-hint">${escapeHtml(field.hint)}</span>` : ""}
    </label>
  `).join("");
  if (mode === "register") {
    const emailInput = authFields.querySelector("[data-student-domain]");
    emailInput?.addEventListener("input", () => updateStudentEmailValidity(emailInput));
    loadRegisterTurmas();
  }
}

async function loadRegisterTurmas() {
  const select = authFields.querySelector("[data-turma-select]");
  if (!select) return;
  try {
    const turmas = await request("/auth/turmas", { auth: false });
    if (!select.isConnected) return;
    select.innerHTML = `<option value="">${turmas.length ? "Selecione sua turma" : "Nenhuma turma cadastrada"}</option>` +
      turmas.map((turma) => `<option value="${escapeHtml(String(turma.id_turma))}">${escapeHtml(turma.codigo_turma)} (${escapeHtml(turma.periodo_turma)})</option>`).join("");
  } catch {
    if (!select.isConnected) return;
    select.innerHTML = '<option value="">Não foi possível carregar as turmas</option>';
  } finally {
    if (select.isConnected) select.disabled = false;
  }
}

function isStudentEmail(value) {
  return String(value || "").trim().toLowerCase().endsWith(`@${STUDENT_EMAIL_DOMAIN}`);
}

function updateStudentEmailValidity(input, required = false, enabled = true) {
  if (!enabled) {
    input.setCustomValidity("");
  } else if (input.value.trim() && !isStudentEmail(input.value)) {
    input.setCustomValidity(STUDENT_EMAIL_ERROR);
  } else if (required && !input.value.trim()) {
    input.setCustomValidity(STUDENT_EMAIL_ERROR);
  } else {
    input.setCustomValidity("");
  }
}

function clearSession() {
  accessToken = null;
  currentUser = null;
  sessionStorage.removeItem(TOKEN_KEY);
}

function showAuth() {
  authScreen.classList.remove("is-hidden");
  appScreen.classList.add("is-hidden");
  closeModal();
}

async function establishSession(payload) {
  accessToken = payload.access_token;
  sessionStorage.setItem(TOKEN_KEY, accessToken);
  currentUser = await request("/auth/me");
  authScreen.classList.add("is-hidden");
  appScreen.classList.remove("is-hidden");
  document.querySelector("#user-name").textContent = currentUser.nome_usuario;
  document.querySelector("#user-role").textContent = currentUser.perfil;
  document.querySelector("#user-avatar").textContent =
    currentUser.nome_usuario.trim().charAt(0).toUpperCase() || "U";
  buildNavigation();
  await showDashboard();
}

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (authMode === "register") {
    const emailInput = authFields.querySelector("[data-student-domain]");
    updateStudentEmailValidity(emailInput);
    if (!authForm.reportValidity()) return;
  }
  const submit = document.querySelector("#auth-submit");
  const errorBox = document.querySelector("#auth-error");
  const values = Object.fromEntries(new FormData(authForm).entries());
  const mode = authMode;
  const endpoint = mode === "mfa"
    ? "/auth/mfa/verify"
    : mode === "login"
    ? "/auth/login"
    : mode === "register" ? "/auth/register" : "/auth/bootstrap";
  if (mode === "mfa") {
    values.challenge_id = pendingMfaChallenge;
  }
  if (mode === "register" && values.turma_id) values.turma_id = Number(values.turma_id);
  else delete values.turma_id;

  submit.disabled = true;
  submit.textContent = "Aguarde...";
  errorBox.textContent = "";
  try {
    const token = await request(endpoint, { method: "POST", body: values, auth: false });
    if ((mode === "login" || mode === "bootstrap") && token.mfa_required) {
      pendingMfaChallenge = token.challenge_id;
      setAuthMode("mfa");
      showToast("Código de verificação enviado por e-mail.");
      return;
    }
    await establishSession(token);
    if (mode === "login" || mode === "register") {
      const email = mode === "login" ? values.email : values.email_usuario;
      await saveBrowserCredentials(email, values.senha);
    }
    showToast(mode === "register" ? "Conta criada com sucesso." : "Acesso realizado.");
  } catch (error) {
    errorBox.textContent = error.message;
  } finally {
    submit.disabled = false;
    submit.textContent = authMode === "login" ? "Entrar"
      : authMode === "register" ? "Criar conta"
        : authMode === "mfa" ? "Verificar código" : "Criar coordenador";
  }
});

document.querySelectorAll(".auth-tab").forEach((tab) => {
  tab.addEventListener("click", () => setAuthMode(tab.dataset.authMode));
});
document.querySelector("#bootstrap-toggle").addEventListener("click", () => {
  setAuthMode(authMode === "bootstrap" || authMode === "mfa" ? "login" : "bootstrap");
});

function canRead(resourceKey) {
  if (resourceKey === "usuarios") return ["coordenador", "gestor"].includes(currentUser?.perfil);
  if (resourceKey === "alertas_estoque") return ["coordenador", "gestor"].includes(currentUser?.perfil);
  if (resourceKey === "logs_auditoria" || resourceKey === "tentativas_login") {
    return ["coordenador", "gestor"].includes(currentUser?.perfil);
  }
  return true;
}

function canWrite(resourceKey, action = "create") {
  if (resources[resourceKey]?.readonly) return false;
  const role = currentUser?.perfil;
  if (resourceKey === "usuarios" || resourceKey === "turmas") {
    return role === "coordenador";
  }
  if (role === "aluno") {
    return action === "create" && studentCreateOnly.has(resourceKey);
  }
  return (writeRoles[resourceKey] || []).includes(role);
}

function buildNavigation() {
  const nav = document.querySelector("#main-nav");
  const visible = Object.keys(resources).filter((key) => key !== "perfis" && canRead(key));
  const sections = [
    { title: "VISÃO GERAL", items: [{ key: "dashboard", title: "Painel", icon: "⌂" }] },
    {
      title: "OPERAÇÃO",
      items: visible.filter((key) => ["maquinas", "setores", "solicitacoes_servico", "ordens_servico", "calendario_preventivo"].includes(key))
        .map((key) => ({ key, title: resources[key].title, icon: resources[key].icon })),
    },
    {
      title: "RECURSOS",
      items: visible.filter((key) => ["itens_almoxarifado", "alertas_estoque", "solicitacoes_compras", "registros_quebra"].includes(key))
        .map((key) => ({ key, title: resources[key].title, icon: resources[key].icon })),
    },
    {
      title: "ADMINISTRAÇÃO",
      items: visible.filter((key) => ["usuarios", "turmas", "logs_auditoria", "tentativas_login"].includes(key))
        .map((key) => ({ key, title: resources[key].title, icon: resources[key].icon })),
    },
  ];

  nav.innerHTML = sections.map((section) => {
    if (!section.items.length) return "";
    return `<div class="nav-group">${section.title}</div>${section.items.map((item) => `
      <button type="button" class="nav-item" data-nav="${escapeHtml(item.key)}">
        <span class="nav-icon">${escapeHtml(item.icon)}</span><span>${escapeHtml(item.title)}</span>
      </button>
    `).join("")}`;
  }).join("");

  nav.querySelectorAll("[data-nav]").forEach((button) => {
    button.addEventListener("click", () => navigate(button.dataset.nav));
  });
}

function updateNavigation(activeKey) {
  document.querySelectorAll(".nav-item").forEach((item) => {
    item.classList.toggle("is-active", item.dataset.nav === activeKey);
  });
  const title = activeKey === "dashboard" ? "Visão geral" : resources[activeKey]?.title || "Visão geral";
  document.querySelector("#page-crumb").textContent = title;
  closeSidebar();
}

function openSidebar() {
  document.querySelector("#sidebar").classList.add("is-open");
  document.querySelector("#sidebar-backdrop").classList.add("is-visible");
}

function closeSidebar() {
  document.querySelector("#sidebar").classList.remove("is-open");
  document.querySelector("#sidebar-backdrop").classList.remove("is-visible");
}

document.querySelector("#menu-toggle").addEventListener("click", openSidebar);
document.querySelector("#sidebar-close").addEventListener("click", closeSidebar);
document.querySelector("#sidebar-backdrop").addEventListener("click", closeSidebar);

function humanize(value) {
  return String(value || "")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function parseApiTimestamp(value) {
  const timestamp = String(value).trim().replace(" ", "T");
  const hasTimeZone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(timestamp);
  return new Date(hasTimeZone ? timestamp : `${timestamp}Z`);
}

function formatDateOnly(value) {
  const date = new Date(`${String(value).slice(0, 10)}T12:00:00Z`);
  if (Number.isNaN(date.valueOf())) return null;
  return date.toLocaleDateString("pt-BR", { timeZone: BRAZIL_TIME_ZONE });
}

function formatValue(value, fieldName = "") {
  if (value === null || value === undefined || value === "") return "—";
  if (fieldName === "ultima_manutencao" && /^\d{4}-\d{2}-\d{2}/.test(String(value))) {
    const date = parseApiTimestamp(value);
    if (!Number.isNaN(date.valueOf())) {
      return date.toLocaleDateString("pt-BR", { timeZone: BRAZIL_TIME_ZONE });
    }
  }
  if (fieldName.includes("criado_em") || fieldName.includes("atualizado_em")) {
    const date = parseApiTimestamp(value);
    if (!Number.isNaN(date.valueOf())) {
      return date.toLocaleString("pt-BR", { timeZone: BRAZIL_TIME_ZONE });
    }
  }
  if (fieldName.startsWith("data_") && /^\d{4}-\d{2}-\d{2}/.test(String(value))) {
    return formatDateOnly(value) || String(value);
  }
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

const BADGE_CLASSES = {
  baixa: "badge-prio badge-prio-low",
  media: "badge-prio badge-prio-medium",
  alta: "badge-prio badge-prio-high",
  critica: "badge-prio badge-prio-critical",
  corretiva: "badge-type-corrective",
  preventiva: "badge-type-preventive",
  preditiva: "badge-type-predictive",
  melhoria: "badge-type-improvement",
  sim: "badge-success",
  nao: "badge-danger",
};

function badgeClass(value) {
  const normalized = String(value || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").trim().toLowerCase();
  return BADGE_CLASSES[normalized] || "badge-neutral";
}

function renderCell(value, name, relationshipLabels = {}) {
  let formattedValue = value;
  if (relationshipLabels[name] && value !== null && value !== undefined) {
    formattedValue = relationshipLabels[name][String(value)] ?? `#${value}`;
  } else if (name === "sucesso" && typeof value === "boolean") {
    formattedValue = value ? "Sim" : "Não";
  }
  const formatted = formatValue(formattedValue, name);
  const badge = name === "prioridade_ss" || name === "tipo_manutencao"
    || name === "criticidade_os" || name === "sucesso"
    ? `<span class="badge ${badgeClass(formattedValue)}">${escapeHtml(formatted)}</span>`
    : escapeHtml(formatted);
  const description = valueDescriptions[name]?.[String(value)];
  return description
    ? `<div class="cell-with-description">${badge}<span class="cell-description">${escapeHtml(description)}</span></div>`
    : badge;
}

const DATE_COLUMNS = new Set(["criado_em", "ultima_manutencao", "data_execucao", "data_proxima_execucao"]);

function isFilterableColumn(config, name) {
  const field = (config.fields || []).find((item) => item.name === name);
  if (field?.ref || field?.type === "select") return true;
  if (name === config.dateField && DATE_COLUMNS.has(name)) return true;
  return name === "sucesso" || name === "acao" || name === "periodo_turma" || name === "frequencia_calendario";
}

function localDateKey(value, name) {
  if (name.startsWith("data_")) return String(value).slice(0, 10);
  const date = parseApiTimestamp(value);
  if (Number.isNaN(date.valueOf())) return String(value).slice(0, 10);
  return date.toLocaleDateString("en-CA", { timeZone: BRAZIL_TIME_ZONE });
}

function sortHeader(config, name) {
  const label = escapeHtml(fieldLabel(config, name));
  const active = currentSort?.field === name;
  const arrow = active ? (currentSort.order === "asc" ? "▲" : "▼") : "↕";
  const nextHint = !active ? "crescente" : currentSort.order === "asc" ? "decrescente" : "sem ordenação";
  return `<th aria-sort="${active ? (currentSort.order === "asc" ? "ascending" : "descending") : "none"}">
    <button class="sort-header${active ? " is-active" : ""}" type="button" data-sort="${escapeHtml(name)}" title="Clique para ordenar (${nextHint})">
      ${label}<span class="sort-arrow" aria-hidden="true">${arrow}</span>
    </button>
  </th>`;
}

function filterableCell(config, row, name, relationshipLabels) {
  const content = renderCell(row[name], name, relationshipLabels);
  const value = row[name];
  if (!isFilterableColumn(config, name) || value === null || value === undefined || value === "") return content;
  const filterValue = DATE_COLUMNS.has(name) ? localDateKey(value, name) : String(value);
  let display = relationshipLabels[name]?.[String(value)] ?? value;
  if (name === "sucesso") display = value ? "Sim" : "Não";
  if (DATE_COLUMNS.has(name)) display = formatDateOnly(filterValue) || filterValue;
  return `<button class="cell-filter" type="button" data-filter-field="${escapeHtml(name)}" data-filter-value="${escapeHtml(filterValue)}" data-filter-label="${escapeHtml(display)}" title="Filtrar por ${escapeHtml(fieldLabel(config, name))}: ${escapeHtml(display)}">${content}</button>`;
}

function makeTable(rows, config, actions = false, relationshipLabels = {}, interactive = false) {
  const columns = config.columns || [];
  if (!rows.length) {
    return `<div class="empty-state">Nenhum registro encontrado.</div>`;
  }
  return `
    <div class="table-wrap">
      <table class="data-table">
        <thead><tr>${columns.map((name) => interactive ? sortHeader(config, name) : `<th>${escapeHtml(fieldLabel(config, name))}</th>`).join("")}${actions ? "<th></th>" : ""}</tr></thead>
        <tbody>
          ${rows.map((row) => `
            <tr>
              ${columns.map((name) => `<td class="${name === config.primary ? "cell-primary" : ""}">${interactive ? filterableCell(config, row, name, relationshipLabels) : renderCell(row[name], name, relationshipLabels)}</td>`).join("")}
              ${actions ? `<td><div class="row-actions">
                ${canWrite(currentResource, "update") ? `<button class="row-action" type="button" data-row-action="edit" data-id="${escapeHtml(row[config.id])}">Editar</button>` : `<button class="row-action" type="button" data-row-action="view" data-id="${escapeHtml(row[config.id])}">Ver</button>`}
                ${currentResource === "itens_almoxarifado" && canWrite(currentResource, "update") ? `<button class="row-action" type="button" data-row-action="stock" data-id="${escapeHtml(row[config.id])}">Movimentar</button>` : ""}
                ${canWrite(currentResource, "delete") ? `<button class="row-action danger" type="button" data-row-action="delete" data-id="${escapeHtml(row[config.id])}">Excluir</button>` : ""}
              </div></td>` : ""}
            </tr>
          `).join("")}
        </tbody>
      </table>
    </div>`;
}

function fieldLabel(config, name) {
  const field = config.fields.find((item) => item.name === name);
  return field?.label || config.fieldLabels?.[name] || humanize(name);
}

function setLoading() {
  pageContent.innerHTML = `<div class="loading-state"><span class="spinner"></span>Carregando dados...</div>`;
}

async function showDashboard() {
  currentResource = null;
  updateNavigation("dashboard");
  pageContent.innerHTML = `
    <div class="page-heading">
      <div><span class="eyebrow">SEU ESPAÇO DE TRABALHO</span><h1>Olá, ${escapeHtml(currentUser.nome_usuario.split(" ")[0])}.</h1><p>Acompanhe os principais indicadores da operação.</p></div>
      <span class="badge">Atualizado agora</span>
    </div>
    <div id="dashboard-stats" class="stat-grid">${Array.from({ length: 2 }, () => `<div class="stat-card"><div class="loading-state"><span class="spinner"></span></div></div>`).join("")}</div>
    <section class="panel">
      <div class="panel-heading"><div><h2>Solicitações recentes</h2><p>Últimos registros de serviço</p></div><button class="panel-link" type="button" data-nav="solicitacoes_servico">Abrir módulo →</button></div>
      <div id="recent-requests"><div class="loading-state"><span class="spinner"></span></div></div>
    </section>
  `;
  pageContent.querySelectorAll("[data-nav]").forEach((button) => {
    button.addEventListener("click", () => navigate(button.dataset.nav));
  });

  try {
    const summary = await request("/dashboard");
    const stats = [
      { title: "Máquinas cadastradas", value: summary.machine_count, note: "Ativos registrados", icon: "⚙" },
      { title: "Solicitações registradas", value: summary.request_count, note: "Registros de serviço", icon: "☷" },
    ];
    document.querySelector("#dashboard-stats").innerHTML = stats.map((stat) => `
      <article class="stat-card">
        <div class="stat-top"><span>${escapeHtml(stat.title)}</span><span class="stat-icon">${escapeHtml(stat.icon)}</span></div>
        <strong class="stat-value">${stat.value}</strong><span class="stat-note">${escapeHtml(stat.note)}</span>
      </article>
    `).join("");
    const labels = await loadRelationshipLabels(resources.solicitacoes_servico);
    document.querySelector("#recent-requests").innerHTML = makeTable(
      summary.recent_requests,
      resources.solicitacoes_servico,
      false,
      labels,
    );
  } catch (error) {
    pageContent.insertAdjacentHTML("beforeend", `<div class="toast error">${escapeHtml(error.message)}</div>`);
  }
}

async function getCollection(resource, offset = 0, query = "", limit = PAGE_SIZE, filters = {}, options = {}) {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  if (query.trim()) params.set("q", query.trim());
  if (options.sort) {
    params.set("sort", options.sort.field);
    params.set("order", options.sort.order);
  }
  if (options.fieldFilter) {
    params.set("field", options.fieldFilter.field);
    params.set("value", options.fieldFilter.value);
  }
  for (const [name, value] of Object.entries(filters)) {
    if (value) params.set(name, value);
  }
  return request(`/${resource}?${params.toString()}`);
}

async function getAllCollection(resource, query = "", filters = {}) {
  const items = [];
  let offset = 0;
  let total = 0;
  do {
    const result = await getCollection(resource, offset, query, 100, filters);
    items.push(...result.items);
    total = result.total;
    if (!result.items.length && offset < total) {
      throw new Error(`Não foi possível carregar todos os registros de ${resource}.`);
    }
    offset += result.items.length;
  } while (offset < total && offset > 0);
  return items;
}

async function loadRelationshipLabels(config) {
  const relationshipFields = (config.fields || []).filter(
    (field) => field.ref && config.columns.includes(field.name),
  );
  const resourceNames = [...new Set(relationshipFields.map(
    (field) => field.refRole === "professor" ? "professores" : field.ref,
  ))];
  const collections = new Map();
  await Promise.all(resourceNames.map(async (resource) => {
    if (!canRead(resource)) {
      if (resource === "usuarios" && currentUser) {
        collections.set(resource, [currentUser]);
      }
      return;
    }
    try {
      collections.set(resource, await getAllCollection(resource));
    } catch (error) {
      if (error.status !== 403) throw error;
    }
  }));
  const labels = {};
  for (const field of relationshipFields) {
    const resource = field.refRole === "professor" ? "professores" : field.ref;
    const items = collections.get(resource) || [];
    labels[field.name] = Object.fromEntries(items.map((item) => [
      String(item[field.refValue]),
      String(item[field.refLabel] ?? item[field.refValue]),
    ]));
  }
  return labels;
}

function navigate(key) {
  if (key === "dashboard") return showDashboard();
  if (!resources[key] || !canRead(key)) {
    showToast("Você não tem acesso a este módulo.", true);
    return;
  }
  currentResource = key;
  currentOffset = 0;
  currentQuery = "";
  currentFilters = {};
  currentSort = null;
  currentFieldFilter = null;
  renderResource();
}

function newRecordLabel(key) {
  const feminine = new Set([
    "turmas",
    "maquinas",
    "solicitacoes_servico",
    "ordens_servico",
    "solicitacoes_compras",
    "calendario_preventivo",
  ]);
  return `${feminine.has(key) ? "Nova" : "Novo"} ${resources[key].singular}`;
}

async function renderResource() {
  const key = currentResource;
  const config = resources[key];
  if (!config) return;
  updateNavigation(key);
  if (key === "calendario_preventivo") {
    await renderPreventiveCalendar(config);
    return;
  }
  const allowCreate = canWrite(key, "create");
  const dateLabels = {
    criado_em: "Data de criação",
    ultima_manutencao: "Data da última manutenção",
    data_execucao: "Data de execução",
    data_proxima_execucao: "Data próxima da execução",
  };
  const filterControls = [
    key === "usuarios" ? `
      <label class="filter-field">
        <span>Perfil</span>
        <select id="profile-filter" class="select">
          <option value="">Todos os perfis</option>
        </select>
      </label>` : "",
    config.dateField ? `
      <label class="filter-field">
        <span>${escapeHtml(dateLabels[config.dateField] || "Data")}: de</span>
        <input id="date-from-filter" class="input" type="date" value="${escapeHtml(currentFilters.date_from || "")}">
      </label>
      <label class="filter-field">
        <span>até</span>
        <input id="date-to-filter" class="input" type="date" value="${escapeHtml(currentFilters.date_to || "")}">
      </label>` : "",
  ].filter(Boolean).join("");
  pageContent.innerHTML = `
    <div class="page-heading">
      <div><span class="eyebrow">GESTÃO DE DADOS</span><h1>${escapeHtml(config.title)}</h1><p>${escapeHtml(config.description)}</p></div>
      <div class="page-actions">
        <label class="search-box"><input id="resource-search" class="input" type="search" placeholder="Buscar registros..." aria-label="Buscar registros" value="${escapeHtml(currentQuery)}"></label>
        ${allowCreate ? `<button class="button button-primary" type="button" data-action="create"><span>＋</span> ${escapeHtml(newRecordLabel(key))}</button>` : ""}
      </div>
    </div>
    ${filterControls ? `<div class="filter-toolbar">${filterControls}</div>` : ""}
    <p class="table-tip">Dica: clique no título de uma coluna para ordenar, ou em um valor da tabela para filtrar por ele.</p>
    <div id="active-filters" class="active-filters"></div>
    <section class="table-panel">
      <div id="resource-table"><div class="loading-state"><span class="spinner"></span>Carregando registros...</div></div>
      <div id="resource-pagination"></div>
    </section>
  `;
  pageContent.querySelector("#resource-search").addEventListener("input", (event) => {
    currentQuery = event.target.value;
    currentOffset = 0;
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(() => loadResourceRows(), 280);
  });
  const updateFilters = () => {
    currentFilters = {
      profile_id: pageContent.querySelector("#profile-filter")?.value || "",
      date_from: pageContent.querySelector("#date-from-filter")?.value || "",
      date_to: pageContent.querySelector("#date-to-filter")?.value || "",
    };
    currentOffset = 0;
    loadResourceRows();
  };
  pageContent.querySelectorAll("#profile-filter, #date-from-filter, #date-to-filter")
    .forEach((input) => input.addEventListener("change", updateFilters));
  pageContent.querySelector("#active-filters").addEventListener("click", (event) => {
    const chip = event.target.closest("[data-clear]");
    if (!chip) return;
    if (chip.dataset.clear === "field") currentFieldFilter = null;
    if (chip.dataset.clear === "date") {
      currentFilters = { ...currentFilters, date_from: "", date_to: "" };
      pageContent.querySelectorAll("#date-from-filter, #date-to-filter").forEach((input) => { input.value = ""; });
    }
    if (chip.dataset.clear === "sort") currentSort = null;
    currentOffset = 0;
    loadResourceRows();
  });
  if (key === "usuarios") {
    try {
      const profiles = await getAllCollection("perfis");
      const profileSelect = pageContent.querySelector("#profile-filter");
      if (profileSelect) {
        profileSelect.innerHTML = `<option value="">Todos os perfis</option>${profiles.map((profile) => `
          <option value="${escapeHtml(profile.id_perfil)}" ${String(currentFilters.profile_id) === String(profile.id_perfil) ? "selected" : ""}>${escapeHtml(profile.nome_perfil)}</option>
        `).join("")}`;
      }
    } catch (error) {
      showToast(`Não foi possível carregar os perfis: ${error.message}`, true);
    }
  }
  pageContent.querySelector("[data-action='create']")?.addEventListener("click", () => openRecordForm("create"));
  await loadResourceRows();
}

function dateKey(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

async function renderPreventiveCalendar(config) {
  const allowCreate = canWrite("calendario_preventivo", "create");
  pageContent.innerHTML = `
    <div class="page-heading">
      <div><span class="eyebrow">PLANEJAMENTO</span><h1>${escapeHtml(config.title)}</h1><p>${escapeHtml(config.description)}</p></div>
      <div class="calendar-heading-actions">
        <div class="calendar-navigation" aria-label="Navegação do calendário">
          <button class="button button-secondary" type="button" data-calendar-month="previous" aria-label="Mês anterior">‹</button>
          <button class="button button-secondary" type="button" data-calendar-month="today">Hoje</button>
          <button class="button button-secondary" type="button" data-calendar-month="next" aria-label="Próximo mês">›</button>
        </div>
        ${allowCreate ? `<button class="button button-primary" type="button" data-action="create"><span>＋</span> ${escapeHtml(newRecordLabel("calendario_preventivo"))}</button>` : ""}
      </div>
    </div>
    <section class="calendar-panel" aria-label="Calendário de manutenções preventivas">
      <div class="calendar-month-heading"><h2 id="calendar-month-label"></h2></div>
      <div class="calendar-scroll">
        <div class="calendar-weekdays" aria-hidden="true">
          ${["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"].map((day) => `<div>${day}</div>`).join("")}
        </div>
        <div id="calendar-days" class="calendar-days">
          <div class="calendar-loading"><span class="spinner"></span>Carregando atividades...</div>
        </div>
      </div>
    </section>
  `;
  pageContent.querySelector("[data-action='create']")?.addEventListener("click", () => openRecordForm("create"));
  pageContent.querySelectorAll("[data-calendar-month]").forEach((button) => {
    button.addEventListener("click", () => {
      if (button.dataset.calendarMonth === "today") {
        const now = new Date();
        calendarMonth = new Date(now.getFullYear(), now.getMonth(), 1);
      } else {
        const monthOffset = button.dataset.calendarMonth === "next" ? 1 : -1;
        calendarMonth = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth() + monthOffset, 1);
      }
      renderCalendarMonth();
    });
  });
  await renderCalendarMonth();
}

async function renderCalendarMonth() {
  const renderSequence = ++calendarRenderSequence;
  const monthLabel = document.querySelector("#calendar-month-label");
  const daysContainer = document.querySelector("#calendar-days");
  if (!monthLabel || !daysContainer) return;

  const monthDate = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth(), 15);
  monthLabel.textContent = monthDate.toLocaleDateString("pt-BR", { month: "long", year: "numeric" });
  daysContainer.innerHTML = `<div class="calendar-loading"><span class="spinner"></span>Carregando atividades...</div>`;

  const firstOfMonth = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth(), 1);
  const firstWeekdayOffset = (firstOfMonth.getDay() + 6) % 7;
  const gridStart = new Date(firstOfMonth.getFullYear(), firstOfMonth.getMonth(), 1 - firstWeekdayOffset);
  const gridEnd = new Date(gridStart.getFullYear(), gridStart.getMonth(), gridStart.getDate() + 41);
  const startKey = dateKey(gridStart);
  const endKey = dateKey(gridEnd);

  try {
    const [items, relationshipLabels] = await Promise.all([
      getAllCollection("calendario_preventivo", "", { date_from: startKey, date_to: endKey }),
      loadRelationshipLabels(resources.calendario_preventivo),
    ]);
    if (
      renderSequence !== calendarRenderSequence
      || currentResource !== "calendario_preventivo"
      || !document.querySelector("#calendar-days")
    ) return;

    const itemsByDate = new Map();
    for (const item of items) {
      const key = String(item.data_proxima_execucao || "").slice(0, 10);
      if (!itemsByDate.has(key)) itemsByDate.set(key, []);
      itemsByDate.get(key).push(item);
    }

    const todayKey = dateKey(new Date());
    const canEdit = canWrite("calendario_preventivo", "update");
    const canDelete = canWrite("calendario_preventivo", "delete");
    const cells = Array.from({ length: 42 }, (_, index) => {
      const day = new Date(gridStart.getFullYear(), gridStart.getMonth(), gridStart.getDate() + index);
      const key = dateKey(day);
      const dayItems = itemsByDate.get(key) || [];
      const classes = [
        "calendar-day",
        day.getMonth() !== calendarMonth.getMonth() ? "is-outside-month" : "",
        key === todayKey ? "is-today" : "",
      ].filter(Boolean).join(" ");
      const events = dayItems.map((item) => {
        const id = item[resources.calendario_preventivo.id];
        const title = item.titulo_calendario || resources.calendario_preventivo.singular;
        const machine = relationshipLabels.maquina_id?.[String(item.maquina_id)] ?? `Máquina #${item.maquina_id}`;
        return `
          <div class="calendar-event">
            <button class="calendar-event-main" type="button" data-calendar-action="${canEdit ? "edit" : "view"}" data-id="${escapeHtml(id)}" aria-label="${escapeHtml(`${canEdit ? "Editar" : "Ver"} ${title}, ${machine}`)}">
              <span>${escapeHtml(title)}</span><small>${escapeHtml(machine)}</small>
            </button>
            ${canDelete ? `<button class="calendar-event-delete" type="button" data-calendar-action="delete" data-id="${escapeHtml(id)}" aria-label="${escapeHtml(`Excluir ${title}`)}">×</button>` : ""}
          </div>`;
      }).join("");
      return `
        <div class="${classes}">
          <span class="calendar-day-number">${day.getDate()}</span>
          <div class="calendar-event-list">${events}</div>
        </div>`;
    }).join("");
    daysContainer.innerHTML = cells;
    daysContainer.querySelectorAll("[data-calendar-action]").forEach((button) => {
      button.addEventListener("click", () => handleRowAction(button.dataset.calendarAction, button.dataset.id));
    });
  } catch (error) {
    if (renderSequence !== calendarRenderSequence || currentResource !== "calendario_preventivo") return;
    daysContainer.innerHTML = `<div class="empty-state calendar-error">Não foi possível carregar o calendário: ${escapeHtml(error.message)}</div>`;
  }
}

async function refreshCurrentResource() {
  if (currentResource === "calendario_preventivo") {
    await renderCalendarMonth();
  } else {
    await loadResourceRows();
  }
}

function applyCellFilter(config, data) {
  const field = data.filterField;
  if (field === config.dateField && DATE_COLUMNS.has(field)) {
    currentFilters = { ...currentFilters, date_from: data.filterValue, date_to: data.filterValue };
    const from = pageContent.querySelector("#date-from-filter");
    const to = pageContent.querySelector("#date-to-filter");
    if (from) from.value = data.filterValue;
    if (to) to.value = data.filterValue;
  } else if (currentFieldFilter?.field === field && currentFieldFilter.value === data.filterValue) {
    currentFieldFilter = null;
  } else {
    currentFieldFilter = { field, value: data.filterValue, label: data.filterLabel };
  }
  currentOffset = 0;
  loadResourceRows();
}

function renderActiveFilters(config) {
  const container = document.querySelector("#active-filters");
  if (!container) return;
  const chips = [];
  if (currentFieldFilter) {
    chips.push(`<button class="filter-chip" type="button" data-clear="field" title="Remover filtro">${escapeHtml(fieldLabel(config, currentFieldFilter.field))}: <strong>${escapeHtml(currentFieldFilter.label)}</strong><span aria-hidden="true">✕</span></button>`);
  }
  if (currentFilters.date_from && currentFilters.date_from === currentFilters.date_to && config.dateField) {
    chips.push(`<button class="filter-chip" type="button" data-clear="date" title="Remover filtro">${escapeHtml(fieldLabel(config, config.dateField))}: <strong>${escapeHtml(formatDateOnly(currentFilters.date_from) || currentFilters.date_from)}</strong><span aria-hidden="true">✕</span></button>`);
  }
  if (currentSort) {
    chips.push(`<button class="filter-chip" type="button" data-clear="sort" title="Remover ordenação">Ordenado por ${escapeHtml(fieldLabel(config, currentSort.field))} <strong>${currentSort.order === "asc" ? "▲ crescente" : "▼ decrescente"}</strong><span aria-hidden="true">✕</span></button>`);
  }
  container.innerHTML = chips.join("");
}

async function loadResourceRows() {
  if (!currentResource) return;
  const key = currentResource;
  const config = resources[key];
  const table = document.querySelector("#resource-table");
  if (!table) return;
  table.innerHTML = `<div class="loading-state"><span class="spinner"></span>Carregando registros...</div>`;
  try {
    const [result, relationshipLabels] = await Promise.all([
      getCollection(key, currentOffset, currentQuery, PAGE_SIZE, currentFilters, {
        sort: currentSort,
        fieldFilter: currentFieldFilter,
      }),
      loadRelationshipLabels(config),
    ]);
    if (key !== currentResource || !document.querySelector("#resource-table")) return;
    table.innerHTML = makeTable(
      result.items,
      config,
      canWrite(key, "update") || canWrite(key, "delete"),
      relationshipLabels,
      true,
    );
    renderActiveFilters(config);
    table.querySelectorAll("[data-sort]").forEach((button) => {
      button.addEventListener("click", () => {
        const field = button.dataset.sort;
        if (currentSort?.field !== field) currentSort = { field, order: "asc" };
        else if (currentSort.order === "asc") currentSort = { field, order: "desc" };
        else currentSort = null;
        currentOffset = 0;
        loadResourceRows();
      });
    });
    table.querySelectorAll("[data-filter-field]").forEach((button) => {
      button.addEventListener("click", () => applyCellFilter(config, button.dataset));
    });
    const from = result.total ? currentOffset + 1 : 0;
    const to = Math.min(currentOffset + result.items.length, result.total);
    document.querySelector("#resource-pagination").innerHTML = `
      <div class="pagination">
        <span>Exibindo ${from}–${to} de ${result.total}</span>
        <div class="pagination-actions">
          <button class="button button-secondary" type="button" data-page="previous" ${currentOffset <= 0 ? "disabled" : ""}>Anterior</button>
          <button class="button button-secondary" type="button" data-page="next" ${currentOffset + PAGE_SIZE >= result.total ? "disabled" : ""}>Próxima</button>
        </div>
      </div>
    `;
    document.querySelectorAll("[data-page]").forEach((button) => {
      button.addEventListener("click", () => {
        currentOffset += button.dataset.page === "next" ? PAGE_SIZE : -PAGE_SIZE;
        loadResourceRows();
      });
    });
    table.querySelectorAll("[data-row-action]").forEach((button) => {
      button.addEventListener("click", () => handleRowAction(button.dataset.rowAction, button.dataset.id));
    });
  } catch (error) {
    table.innerHTML = `<div class="empty-state">${escapeHtml(error.message)}</div>`;
  }
}

async function handleRowAction(action, id) {
  const key = currentResource;
  const config = resources[key];
  if (!config || !canRead(key)) return;
  if (action === "delete") {
    if (!canWrite(key, "delete")) return;
    if (!window.confirm(`Excluir este registro de ${config.singular}? Esta ação não pode ser desfeita.`)) return;
    try {
      await request(`/${key}/${encodeURIComponent(id)}`, { method: "DELETE" });
      showToast("Registro removido.");
      await refreshCurrentResource();
    } catch (error) {
      showToast(error.message, true);
    }
    return;
  }
  if (action === "stock") {
    if (key !== "itens_almoxarifado" || !canWrite(key, "update")) return;
    try {
      openStockMovementForm(await request(`/${key}/${encodeURIComponent(id)}`));
    } catch (error) {
      showToast(error.message, true);
    }
    return;
  }
  if (action === "view" || action === "edit") {
    if (action === "edit" && !canWrite(key, "update")) return;
    try {
      const record = await request(`/${key}/${encodeURIComponent(id)}`);
      if (action === "view") {
        showRecordDetails(record, config, await loadRelationshipLabels(config));
      }
      else openRecordForm("edit", record);
    } catch (error) {
      showToast(error.message, true);
    }
  }
}

async function renderField(field, record, mode) {
  if (currentUser.perfil === "aluno" && field.owner) return "";
  if (field.name === "senha" && mode === "edit") {
    return `
      <label class="field">
        <span class="field-label">${escapeHtml(field.label)}</span>
        <input class="input" name="senha" type="password" minlength="12" maxlength="128" autocomplete="new-password" placeholder="Deixe vazio para manter">
        <span class="field-hint">${escapeHtml(field.hint || "")}</span>
      </label>`;
  }

  const currentValue = record?.[field.name] ?? (mode === "create" ? field.defaultValue : undefined);
  const required = field.required && !(mode === "edit" && field.editOptional);
  const commonAttrs = `${required ? "required" : ""} ${field.maxLength ? `maxlength="${field.maxLength}"` : ""} ${field.minLength ? `minlength="${field.minLength}"` : ""} ${field.min !== undefined ? `min="${field.min}"` : ""}`;
  let control;
  if (field.options) {
    control = `<select class="select" name="${escapeHtml(field.name)}" ${required ? "required" : ""} ${field.nullable ? "data-nullable='true'" : ""}>
      ${field.nullable ? `<option value="">Não definido</option>` : ""}
      ${field.options.map((option) => `<option value="${escapeHtml(option)}" ${option === currentValue ? "selected" : ""}>${escapeHtml(option)}</option>`).join("")}
    </select>`;
  } else if (field.ref && (
    field.refRole === "professor"
    || field.ref !== "usuarios"
    || ["coordenador", "gestor"].includes(currentUser.perfil)
  )) {
    try {
      const collection = await getAllCollection(
        field.refRole === "professor" ? "professores" : field.ref,
      );
      const options = collection.map((item) => {
        const value = item[field.refValue];
        const label = item[field.refLabel] ?? value;
        return `<option value="${escapeHtml(value)}" ${String(value) === String(currentValue ?? "") ? "selected" : ""}>${escapeHtml(label)}</option>`;
      }).join("");
      control = `<select class="select" name="${escapeHtml(field.name)}" ${required ? "required" : ""} ${field.nullable ? "data-nullable='true'" : ""}>
        ${field.nullable ? `<option value="">Não definido</option>` : `<option value="">Selecione...</option>`}
        ${options}
      </select>`;
    } catch (error) {
      throw new Error(`Não foi possível carregar opções de ${field.label}: ${error.message}`);
    }
  } else if (field.type === "textarea") {
    control = `<textarea class="textarea" name="${escapeHtml(field.name)}" ${commonAttrs} ${field.nullable ? "data-nullable='true'" : ""}>${escapeHtml(currentValue ?? "")}</textarea>`;
  } else {
    const inputType = field.type || "text";
    control = `<input class="input" name="${escapeHtml(field.name)}" type="${escapeHtml(inputType)}" ${commonAttrs}
      value="${escapeHtml(currentValue ?? (mode === "create" ? field.defaultValue ?? "" : ""))}"
      ${field.nullable ? "data-nullable='true'" : ""}
      ${inputType === "number" ? 'step="1"' : ""}>`;
  }
  const initialHint = field.descriptions?.[currentValue] || field.hint;
  return `<label class="field ${field.type === "textarea" ? "field-full" : ""}">
    <span class="field-label">${escapeHtml(field.label)}${required ? " *" : ""}</span>
    ${control}
    ${initialHint ? `<span class="field-hint" data-field-hint="${escapeHtml(field.name)}">${escapeHtml(initialHint)}</span>` : ""}
  </label>`;
}

const PHOTO_RESOURCE = "solicitacoes_servico";
const PHOTO_MAX_COUNT = 10;
const PHOTO_MAX_DIMENSION = 1600;
let modalObjectUrls = [];

function trackObjectUrl(url) {
  modalObjectUrls.push(url);
  return url;
}

function photoPath(id, photoId = "") {
  return `/${PHOTO_RESOURCE}/${encodeURIComponent(id)}/fotos${photoId ? `/${encodeURIComponent(photoId)}` : ""}`;
}

async function photoFetch(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_ROOT}${path}`, {
      ...options,
      headers: { ...(options.headers || {}), Authorization: `Bearer ${accessToken}` },
    });
  } catch {
    throw new Error("Não foi possível conectar à API. Verifique se o servidor está ativo.");
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new Error(readableError(payload, `Erro HTTP ${response.status}`));
  }
  return response;
}

// Reduz a foto da câmera (que pode ter vários MB) antes de enviar.
function compressPhoto(file) {
  return new Promise((resolve, reject) => {
    const sourceUrl = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      const scale = Math.min(1, PHOTO_MAX_DIMENSION / Math.max(image.naturalWidth, image.naturalHeight));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
      canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
      URL.revokeObjectURL(sourceUrl);
      canvas.toBlob(
        (blob) => (blob ? resolve(blob) : reject(new Error("Não foi possível processar a foto."))),
        "image/jpeg",
        0.82,
      );
    };
    image.onerror = () => {
      URL.revokeObjectURL(sourceUrl);
      reject(new Error(`Formato de imagem não suportado: ${file.name || "foto"}`));
    };
    image.src = sourceUrl;
  });
}

async function loadPhotos(id) {
  const { items } = await (await photoFetch(photoPath(id))).json();
  return Promise.all(items.map(async (item) => {
    const blob = await (await photoFetch(photoPath(id, item.id_foto))).blob();
    return { ...item, url: trackObjectUrl(URL.createObjectURL(blob)) };
  }));
}

function photoFieldHtml() {
  return `<div class="field field-full photo-field">
    <span class="field-label">Fotos do problema</span>
    <div class="photo-actions">
      <label class="button button-secondary photo-pick">
        <input class="photo-input" type="file" accept="image/*" capture="environment" data-photo-input>
        📷 Tirar foto
      </label>
      <label class="button button-secondary photo-pick">
        <input class="photo-input" type="file" accept="image/*" multiple data-photo-input>
        🖼 Escolher do dispositivo
      </label>
    </div>
    <span class="field-hint">No celular ou tablet, “Tirar foto” abre a câmera. Até ${PHOTO_MAX_COUNT} fotos por solicitação.</span>
    <div class="photo-grid" data-photo-grid></div>
  </div>`;
}

function renderPhotoGrid(grid, state) {
  const visible = [
    ...state.existing.filter((photo) => !state.removed.has(photo.id_foto)).map((photo) => ({ url: photo.url, key: `e${photo.id_foto}` })),
    ...state.pending.map((photo, index) => ({ url: photo.url, key: `p${index}` })),
  ];
  grid.innerHTML = visible.length
    ? visible.map((photo) => `<figure class="photo-thumb">
        <a href="${escapeHtml(photo.url)}" target="_blank" rel="noopener"><img src="${escapeHtml(photo.url)}" alt="Foto da solicitação"></a>
        <button class="photo-remove" type="button" data-photo-remove="${photo.key}" aria-label="Remover foto">×</button>
      </figure>`).join("")
    : `<span class="field-hint">Nenhuma foto adicionada.</span>`;
  grid.querySelectorAll("[data-photo-remove]").forEach((button) => {
    button.addEventListener("click", () => {
      const key = button.dataset.photoRemove;
      if (key.startsWith("e")) state.removed.add(Number(key.slice(1)));
      else state.pending.splice(Number(key.slice(1)), 1);
      renderPhotoGrid(grid, state);
    });
  });
}

async function setupPhotoField(form, record) {
  const state = { existing: [], removed: new Set(), pending: [] };
  form.querySelector(".form-grid").insertAdjacentHTML("beforeend", photoFieldHtml());
  const grid = form.querySelector("[data-photo-grid]");
  renderPhotoGrid(grid, state);
  if (record) {
    grid.innerHTML = `<span class="field-hint">Carregando fotos...</span>`;
    try {
      state.existing = await loadPhotos(record[resources[PHOTO_RESOURCE].id]);
    } catch (error) {
      showToast(`Não foi possível carregar as fotos: ${error.message}`, true);
    }
    renderPhotoGrid(grid, state);
  }
  form.querySelectorAll("[data-photo-input]").forEach((input) => {
    input.addEventListener("change", async () => {
      const files = [...input.files];
      input.value = "";
      for (const file of files) {
        const total = state.existing.length - state.removed.size + state.pending.length;
        if (total >= PHOTO_MAX_COUNT) {
          showToast(`Cada solicitação aceita no máximo ${PHOTO_MAX_COUNT} fotos.`, true);
          break;
        }
        try {
          const blob = await compressPhoto(file);
          state.pending.push({ blob, url: trackObjectUrl(URL.createObjectURL(blob)) });
        } catch (error) {
          showToast(error.message, true);
        }
      }
      renderPhotoGrid(grid, state);
    });
  });
  return state;
}

async function savePhotoChanges(id, state) {
  const failures = [];
  for (const photoId of state.removed) {
    try {
      await photoFetch(photoPath(id, photoId), { method: "DELETE" });
    } catch (error) {
      failures.push(error.message);
    }
  }
  for (const photo of state.pending) {
    try {
      await photoFetch(photoPath(id), {
        method: "POST",
        headers: { "Content-Type": photo.blob.type || "image/jpeg" },
        body: photo.blob,
      });
    } catch (error) {
      failures.push(error.message);
    }
  }
  if (failures.length) {
    throw new Error(`Registro salvo, mas ${failures.length} foto(s) não foram salvas: ${failures[0]}`);
  }
}

async function showPhotoGallery(container, id) {
  container.innerHTML = `<span class="field-hint">Carregando fotos...</span>`;
  try {
    const photos = await loadPhotos(id);
    container.innerHTML = photos.length
      ? photos.map((photo) => `<figure class="photo-thumb"><a href="${escapeHtml(photo.url)}" target="_blank" rel="noopener"><img src="${escapeHtml(photo.url)}" alt="Foto da solicitação"></a></figure>`).join("")
      : `<span class="field-hint">Nenhuma foto anexada.</span>`;
  } catch (error) {
    container.innerHTML = `<span class="field-hint">${escapeHtml(error.message)}</span>`;
  }
}

async function openRecordForm(mode, record = null) {
  const key = currentResource;
  const config = resources[key];
  if (!config || !canWrite(key, mode === "create" ? "create" : "update")) return;
  const root = document.querySelector("#modal-root");
  root.innerHTML = `
    <div class="modal-backdrop" data-modal-backdrop>
      <section class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <header class="modal-header">
          <div><span class="eyebrow">${mode === "create" ? "NOVO REGISTRO" : "EDITAR REGISTRO"}</span><h2 id="modal-title">${mode === "create" ? "Cadastrar" : "Editar"} ${escapeHtml(config.singular)}</h2><p>Campos marcados com * são obrigatórios.</p></div>
          <button class="icon-button" type="button" data-close-modal aria-label="Fechar">×</button>
        </header>
        <form id="record-form" class="modal-form">
          <div class="form-grid"><div class="loading-state"><span class="spinner"></span>Preparando formulário...</div></div>
          <div class="modal-actions"><button class="button button-secondary" type="button" data-close-modal>Cancelar</button><button class="button button-primary" type="submit">${mode === "create" ? "Cadastrar" : "Salvar alterações"}</button></div>
        </form>
      </section>
    </div>`;
  root.querySelectorAll("[data-close-modal]").forEach((button) => button.addEventListener("click", closeModal));
  root.querySelector("[data-modal-backdrop]").addEventListener("click", (event) => {
    if (event.target === event.currentTarget) closeModal();
  });

  let fields;
  try {
    fields = await Promise.all(config.fields.map((field) => renderField(field, record, mode)));
  } catch (error) {
    closeModal();
    showToast(error.message, true);
    return;
  }
  const form = root.querySelector("#record-form");
  if (!form) return;
  form.querySelector(".form-grid").innerHTML = fields.filter(Boolean).join("");
  const photoState = key === PHOTO_RESOURCE ? await setupPhotoField(form, record) : null;
  form.querySelectorAll("select").forEach((select) => {
    const field = config.fields.find((item) => item.name === select.name);
    if (field?.descriptions) {
      select.addEventListener("change", () => {
        const hint = form.querySelector(`[data-field-hint="${field.name}"]`);
        if (hint) hint.textContent = field.descriptions[select.value] || "";
      });
    }
  });
  if (key === "usuarios") {
    const emailInput = form.elements.namedItem("email_usuario");
    const profileSelect = form.elements.namedItem("perfil_id");
    const updateUserEmailValidity = () => {
      if (!emailInput || !profileSelect) return;
      const selectedRole = profileSelect.selectedOptions[0]?.textContent.trim().toLowerCase();
      const profileChangedToStudent = mode === "edit"
        && selectedRole === "aluno"
        && String(profileSelect.value) !== String(record?.perfil_id);
      const emailChanged = mode === "create"
        || emailInput.value.trim().toLowerCase() !== String(record?.email_usuario || "").toLowerCase();
      const validateDomain = selectedRole === "aluno" && (emailChanged || profileChangedToStudent);
      updateStudentEmailValidity(
        emailInput,
        mode === "create" && selectedRole === "aluno",
        validateDomain,
      );
    };
    emailInput?.addEventListener("input", updateUserEmailValidity);
    profileSelect?.addEventListener("change", updateUserEmailValidity);
    updateUserEmailValidity();
  }
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!form.reportValidity()) return;
    const button = form.querySelector("[type='submit']");
    button.disabled = true;
    button.textContent = "Salvando...";
    const payload = {};
    for (const field of config.fields) {
      if (currentUser.perfil === "aluno" && field.owner) continue;
      const input = form.elements.namedItem(field.name);
      if (!input) continue;
      const rawValue = input.value.trim();
      if (!rawValue) {
        if (mode === "edit" && field.nullable && field.name !== "senha") payload[field.name] = null;
        continue;
      }
      payload[field.name] = field.type === "number" || field.ref ? Number(rawValue) : rawValue;
    }
    try {
      const path = mode === "create" ? `/${key}` : `/${key}/${encodeURIComponent(record[config.id])}`;
      const saved = await request(path, { method: mode === "create" ? "POST" : "PATCH", body: payload });
      if (photoState) {
        try {
          await savePhotoChanges(saved[config.id], photoState);
        } catch (photoError) {
          closeModal();
          showToast(photoError.message, true);
          await refreshCurrentResource();
          return;
        }
      }
      if (key === "calendario_preventivo" && payload.data_proxima_execucao) {
        const [year, month] = payload.data_proxima_execucao.split("-").map(Number);
        calendarMonth = new Date(year, month - 1, 1);
      }
      closeModal();
      showToast(mode === "create" ? "Registro cadastrado." : "Alterações salvas.");
      await refreshCurrentResource();
    } catch (error) {
      showToast(error.message, true);
      button.disabled = false;
      button.textContent = mode === "create" ? "Cadastrar" : "Salvar alterações";
    }
  });
}

function showRecordDetails(record, config, relationshipLabels = {}) {
  const root = document.querySelector("#modal-root");
  const entries = Object.entries(record).filter(
    ([key]) => !["status", "status_vivo"].includes(key),
  );
  root.innerHTML = `
    <div class="modal-backdrop" data-modal-backdrop>
      <section class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <header class="modal-header"><div><span class="eyebrow">DETALHES</span><h2 id="modal-title">${escapeHtml(config.singular)}</h2></div><button class="icon-button" type="button" data-close-modal aria-label="Fechar">×</button></header>
        <div class="modal-form"><div class="form-grid">
          ${entries.map(([key, value]) => {
            const relatedValue = relationshipLabels[key] && value !== null && value !== undefined
              ? relationshipLabels[key][String(value)] ?? `#${value}`
              : key === "sucesso" && typeof value === "boolean"
                ? value ? "Sim" : "Não"
                : value;
            return `<div class="field"><span class="field-label">${escapeHtml(fieldLabel(config, key))}</span><span class="input">${escapeHtml(formatValue(relatedValue, key))}</span></div>`;
          }).join("")}
          ${config === resources[PHOTO_RESOURCE] ? `<div class="field field-full"><span class="field-label">Fotos</span><div class="photo-grid" data-photo-gallery></div></div>` : ""}
        </div><div class="modal-actions"><button class="button button-secondary" type="button" data-close-modal>Fechar</button></div></div>
      </section>
    </div>`;
  root.querySelectorAll("[data-close-modal]").forEach((button) => button.addEventListener("click", closeModal));
  root.querySelector("[data-modal-backdrop]").addEventListener("click", (event) => {
    if (event.target === event.currentTarget) closeModal();
  });
  const gallery = root.querySelector("[data-photo-gallery]");
  if (gallery) showPhotoGallery(gallery, record[config.id]);
}

function openStockMovementForm(item) {
  const root = document.querySelector("#modal-root");
  const unit = item.unidade_medida || "UN";
  root.innerHTML = `
    <div class="modal-backdrop" data-modal-backdrop>
      <section class="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
        <header class="modal-header"><div><span class="eyebrow">MOVIMENTAR ESTOQUE</span><h2 id="modal-title">${escapeHtml(item.nome_ferramenta)}</h2><p>Quantidade atual: ${escapeHtml(String(item.quantidade_atual))} ${escapeHtml(unit)}</p></div><button class="icon-button" type="button" data-close-modal aria-label="Fechar">×</button></header>
        <form class="modal-form" id="stock-form" novalidate>
          <div class="form-grid">
            <label class="field"><span class="field-label">Tipo *</span>
              <select class="select" name="tipo" required>
                <option value="entrada">Entrada (acrescentar)</option>
                <option value="saida">Saída (retirar)</option>
              </select>
            </label>
            <label class="field"><span class="field-label">Quantidade *</span>
              <input class="input" name="quantidade" type="number" min="1" step="1" required value="1">
            </label>
          </div>
          <div class="modal-actions">
            <button class="button button-secondary" type="button" data-close-modal>Cancelar</button>
            <button class="button button-primary" type="submit">Confirmar</button>
          </div>
        </form>
      </section>
    </div>`;
  root.querySelectorAll("[data-close-modal]").forEach((button) => button.addEventListener("click", closeModal));
  root.querySelector("[data-modal-backdrop]").addEventListener("click", (event) => {
    if (event.target === event.currentTarget) closeModal();
  });
  root.querySelector("#stock-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const form = event.currentTarget;
    const quantity = Number.parseInt(form.quantidade.value, 10);
    if (!Number.isInteger(quantity) || quantity < 1) {
      showToast("Informe uma quantidade maior que zero.", true);
      return;
    }
    const submit = form.querySelector("[type=submit]");
    submit.disabled = true;
    try {
      const updated = await request(`/itens_almoxarifado/${encodeURIComponent(item.id_ferramenta)}/movimentacao`, {
        method: "POST",
        body: { tipo: form.tipo.value, quantidade: quantity },
      });
      closeModal();
      showToast(`Estoque atualizado: ${updated.quantidade_atual} ${unit}.`);
      await refreshCurrentResource();
    } catch (error) {
      submit.disabled = false;
      showToast(error.message, true);
    }
  });
}

function closeModal() {
  document.querySelector("#modal-root").innerHTML = "";
  modalObjectUrls.forEach((url) => URL.revokeObjectURL(url));
  modalObjectUrls = [];
}

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    closeModal();
    closeSidebar();
  }
});

document.querySelector("#logout-button").addEventListener("click", () => {
  clearSession();
  showAuth();
  setAuthMode("login");
});

async function restoreSession() {
  if (!accessToken) {
    showAuth();
    setAuthMode("login");
    return;
  }
  try {
    currentUser = await request("/auth/me");
    authScreen.classList.add("is-hidden");
    appScreen.classList.remove("is-hidden");
    document.querySelector("#user-name").textContent = currentUser.nome_usuario;
    document.querySelector("#user-role").textContent = currentUser.perfil;
    document.querySelector("#user-avatar").textContent = currentUser.nome_usuario.trim().charAt(0).toUpperCase() || "U";
    buildNavigation();
    await showDashboard();
  } catch {
    clearSession();
    showAuth();
    setAuthMode("login");
  }
}

setAuthMode("login");
checkBootstrapAvailable();
restoreSession();
