// ============================================================================
// CLIENTE HTTP DA API ATLAS (frontend/js/api.js)
// Onde mexer:
// - Para adicionar novos endpoints do backend, use o helper `requestJson(path, options)`.
// - Este módulo é estritamente uma camada de transporte HTTP: não manipula DOM,
//   player do YouTube ou TTS diretamente (essa orquestração fica em js/script.js).
// ============================================================================

import {
    API_BASE_URL,
    clearConversationId,
    clearToken,
    extrairMensagemErro,
    getToken
} from "./auth.js";

function criarErroHttp(mensagem, status) {
    const erro = new Error(mensagem);
    erro.status = status;
    return erro;
}

/**
 * Executa requisições autenticadas contra a API usando o Bearer token salvo.
 * Centraliza tratamento de 401 (redireciona ao login) e extração de erros HTTP.
 */
async function requestJson(path, options = {}) {
    const token = getToken();
    if (!token) {
        clearToken();
        clearConversationId();
        window.location.href = "./login.html";
        throw criarErroHttp("Sessão expirada. Faça login novamente.", 401);
    }

    const headers = {
        "Authorization": `Bearer ${token}`,
        ...(options.headers || {})
    };

    if (options.body !== undefined && !headers["Content-Type"]) {
        headers["Content-Type"] = "application/json";
    }

    const response = await fetch(`${API_BASE_URL}${path}`, {
        ...options,
        headers
    });

    if (response.status === 401) {
        clearToken();
        clearConversationId();
        window.location.href = "./login.html";
        throw criarErroHttp("Sessão expirada. Faça login novamente.", 401);
    }

    let dados = null;
    try {
        dados = await response.json();
    } catch {
        dados = null;
    }

    if (!response.ok) {
        const mensagem = extrairMensagemErro(
            dados,
            `Erro na requisição (${response.status}).`
        );
        throw criarErroHttp(mensagem, response.status);
    }

    return dados;
}

/**
 * Envia comando/mensagem ao endpoint POST /commands/.
 * Contrato CommandResponse esperado:
 * { tipo: "conversa"|"clarification"|"lembrete"|"musica", acao, mensagem, dados, musica_id, conversation_id }
 */
export async function enviaComandos(texto, conversationId = null) {
    const payload = {
        text: texto,
        ...(conversationId ? { conversation_id: conversationId } : {})
    };

    return requestJson("/commands/", {
        method: "POST",
        body: JSON.stringify(payload)
    });
}

/**
 * Lista todos os lembretes do usuário autenticado (GET /reminders/get_all).
 */
export async function buscarLembretes() {
    return requestJson("/reminders/get_all", {
        method: "GET"
    });
}

/**
 * Carrega o histórico de mensagens de uma conversa (GET /conversations/{id}/messages).
 */
export async function buscarMensagensConversa(conversationId) {
    if (!conversationId) return [];
    return requestJson(
        `/conversations/${encodeURIComponent(conversationId)}/messages`,
        { method: "GET" }
    );
}
