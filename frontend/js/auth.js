// ============================================================================
// MÓDULO DE AUTENTICAÇÃO E SESSÃO (frontend/js/auth.js)
// Onde mexer:
// - URL base da API: ajuste `resolverApiBaseUrl()` ou defina
//   `window.ATLAS_API_URL` / `localStorage.setItem("atlasApiUrl", "...")`.
// - Chaves de armazenamento: `TOKEN_STORAGE_KEY` e `CONVERSATION_STORAGE_KEY`.
// - Fluxo de sessão: `fazerLogin`, `fazerCadastro`, `verificarSessao` (`GET /auth/me`) e `logout`.
// ============================================================================

/**
 * Resolve a URL base da API seguindo a ordem de prioridade:
 * 1. Override explícito global (`window.ATLAS_API_URL`).
 * 2. Override salvo localmente (`localStorage.getItem("atlasApiUrl")`).
 * 3. Mesma origem automática quando servido pelo FastAPI em `/app` ou `/app/`
 *    (ideal para 1 túnel HTTPS único como cloudflared, sem problemas de CORS).
 * 4. Fallback local padrão (`http://127.0.0.1:8000`) para servidores estáticos separados.
 */
function resolverApiBaseUrl() {
    if (window.ATLAS_API_URL) {
        return String(window.ATLAS_API_URL).replace(/\/+$/, "");
    }

    const urlSalva = localStorage.getItem("atlasApiUrl");
    if (urlSalva) {
        return urlSalva.replace(/\/+$/, "");
    }

    const pathname = window.location?.pathname || "";
    if (pathname === "/app" || pathname.startsWith("/app/")) {
        return String(window.location.origin || "").replace(/\/+$/, "");
    }

    return "http://127.0.0.1:8000";
}

export const API_BASE_URL = resolverApiBaseUrl();

// Estratégia única de armazenamento de sessão no cliente (evita duplicação sessionStorage vs localStorage).
export const TOKEN_STORAGE_KEY = "accessToken";
export const CONVERSATION_STORAGE_KEY = "atlasConversationId";

export function getToken() {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setToken(token) {
    if (!token) return;
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
    // Limpa eventual resquício legado em sessionStorage.
    sessionStorage.removeItem(TOKEN_STORAGE_KEY);
}

export function clearToken() {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    sessionStorage.removeItem(TOKEN_STORAGE_KEY);
}

export function clearConversationId() {
    localStorage.removeItem(CONVERSATION_STORAGE_KEY);
}

/**
 * Converte respostas de erro do FastAPI/Pydantic (string ou lista de validação 422)
 * em uma mensagem legível para exibição na interface.
 */
export function extrairMensagemErro(dados, fallback = "Ocorreu um erro inesperado.") {
    if (!dados) return fallback;

    if (typeof dados.detail === "string" && dados.detail.trim()) {
        return dados.detail;
    }

    if (Array.isArray(dados.detail) && dados.detail.length > 0) {
        const mensagens = dados.detail
            .map((item) => {
                if (typeof item === "string") return item;
                if (item && typeof item.msg === "string") {
                    const campo = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
                    return campo ? `${campo}: ${item.msg}` : item.msg;
                }
                return null;
            })
            .filter(Boolean);

        if (mensagens.length > 0) {
            return mensagens.join(" | ");
        }
    }

    if (typeof dados.message === "string" && dados.message.trim()) {
        return dados.message;
    }

    return fallback;
}

function redirecionarParaLogin() {
    window.location.href = "./login.html";
}

/**
 * Autentica o usuário em POST /auth/login e persiste o token JWT retornado.
 */
export async function fazerLogin(email, password) {
    const resposta = await fetch(`${API_BASE_URL}/auth/login`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ email, password })
    });

    let dados = null;
    try {
        dados = await resposta.json();
    } catch {
        dados = null;
    }

    if (!resposta.ok) {
        throw new Error(
            extrairMensagemErro(dados, "E-mail ou senha inválidos.")
        );
    }

    if (!dados?.access_token) {
        throw new Error("Resposta de autenticação inválida do servidor.");
    }

    setToken(dados.access_token);
    return dados.access_token;
}

/**
 * Valida se o token salvo continua aceito pelo backend (GET /auth/me).
 * Se ausente ou rejeitado (401/403), limpa a sessão e redireciona para login.html.
 */
export async function verificarSessao() {
    const token = getToken();

    if (!token) {
        clearToken();
        clearConversationId();
        redirecionarParaLogin();
        return false;
    }

    const resposta = await fetch(`${API_BASE_URL}/auth/me`, {
        method: "GET",
        headers: {
            "Authorization": `Bearer ${token}`
        }
    });

    if (resposta.status === 401 || resposta.status === 403) {
        clearToken();
        clearConversationId();
        redirecionarParaLogin();
        return false;
    }

    if (!resposta.ok) {
        let dados = null;
        try {
            dados = await resposta.json();
        } catch {
            dados = null;
        }
        throw new Error(
            extrairMensagemErro(dados, "Falha ao validar sessão com o servidor.")
        );
    }

    return true;
}

/**
 * Verifica silenciosamente se já existe sessão válida (usado em login.html para auto-redirecionar).
 */
export async function checarTokenAtivo() {
    const token = getToken();
    if (!token) return false;

    try {
        const resposta = await fetch(`${API_BASE_URL}/auth/me`, {
            method: "GET",
            headers: {
                "Authorization": `Bearer ${token}`
            }
        });
        if (resposta.ok) {
            return true;
        }
        if (resposta.status === 401 || resposta.status === 403) {
            clearToken();
            clearConversationId();
        }
        return false;
    } catch {
        return false;
    }
}

export async function iniciar() {
    return verificarSessao();
}

export function logout() {
    clearToken();
    clearConversationId();
    redirecionarParaLogin();
}

/**
 * Valida força da senha no cliente com os mesmos critérios exigidos pelo backend.
 * Onde mexer: mantenha esta regra sempre alinhada a `backend/app/schemas/user_schema.py`.
 */
export function validarSenhaForte(senha) {
    const valor = typeof senha === "string" ? senha : "";

    const criterios = {
        minLength: valor.length >= 8,
        hasUpper: /[A-Z]/.test(valor),
        hasLower: /[a-z]/.test(valor),
        hasNumber: /[0-9]/.test(valor),
        hasSpecial: /[^A-Za-z0-9\s]/.test(valor)
    };

    const mensagensFaltantes = [];
    if (!criterios.minLength) mensagensFaltantes.push("mínimo de 8 caracteres");
    if (!criterios.hasUpper) mensagensFaltantes.push("1 letra maiúscula");
    if (!criterios.hasLower) mensagensFaltantes.push("1 letra minúscula");
    if (!criterios.hasNumber) mensagensFaltantes.push("1 número");
    if (!criterios.hasSpecial) mensagensFaltantes.push("1 caractere especial");

    return {
        valida: mensagensFaltantes.length === 0,
        criterios,
        mensagensFaltantes
    };
}

/**
 * Cria um novo usuário em POST /users/ tratando conflito de e-mail (409) e erros de validação (422).
 */
export async function fazerCadastro(name, email, password) {
    const resposta = await fetch(`${API_BASE_URL}/users/`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({ name, email, password })
    });

    let dados = null;
    try {
        dados = await resposta.json();
    } catch {
        dados = null;
    }

    if (!resposta.ok) {
        const fallback =
            resposta.status === 409
                ? "Este e-mail já está cadastrado."
                : "Não foi possível criar a conta.";
        throw new Error(extrairMensagemErro(dados, fallback));
    }

    return dados;
}
