// ============================================================================
// ORQUESTRADOR PRINCIPAL DA INTERFACE (frontend/js/script.js)
// Onde mexer:
// - Inicialização da página: validação de sessão (`iniciar`), relógio e dados iniciais.
// - Envio e renderização de conversa: `processarComandoUsuario` e `adicionarMensagemNoHistorico`.
//   REGRA DE SEGURANÇA: sempre usar `textContent` (nunca `innerHTML`) para evitar XSS.
// - Reação por tipo de `CommandResponse`:
//   `conversa`, `clarification`, `musica` -> `tocarMusica`, `lembrete` -> `carregarLembretes`.
// ============================================================================

import {
    buscarLembretes,
    buscarMensagensConversa,
    enviaComandos
} from "./api.js";
import {
    CONVERSATION_STORAGE_KEY,
    clearConversationId,
    iniciar,
    logout
} from "./auth.js";
import { tocarMusica } from "./music.js";
import {
    falar,
    inicializarVoz,
    pararVoz,
    setOnVoiceCommandHandler,
    setOnVoiceError,
    setOnVoiceStateChange,
    setOnVoiceTranscriptChange
} from "./voice.js";

let currentConversationId = localStorage.getItem(CONVERSATION_STORAGE_KEY);
let enviandoComando = false;

function obterElementos() {
    return {
        currentTime: document.getElementById("current-time"),
        currentDate: document.getElementById("current-date"),
        assistantMessage: document.getElementById("assistant-message"),
        chatHistory: document.getElementById("chat-history"),
        statusIndicator: document.getElementById("status-indicator"),
        errorBanner: document.getElementById("error-banner"),
        chatForm: document.getElementById("chat-form"),
        messageInput: document.getElementById("message-input"),
        sendButton: document.getElementById("send-button"),
        newConversationButton: document.getElementById("new-conversation-button"),
        logoutButton: document.getElementById("logout-button"),
        listenButton: document.getElementById("listen-button"),
        voiceStatus: document.getElementById("voice-status"),
        voiceTranscript: document.getElementById("voice-transcript"),
        voiceError: document.getElementById("voice-error"),
        voiceAutoSend: document.getElementById("voice-auto-send"),
        voiceSendButton: document.getElementById("voice-send-button"),
        reminderText: document.getElementById("reminder-text"),
        reminderTime: document.getElementById("reminder-time"),
        remindersList: document.getElementById("reminders-list")
    };
}

function atualizarRelogio(elementos) {
    const agora = new Date();
    if (elementos.currentTime) {
        elementos.currentTime.textContent = agora.toLocaleTimeString("pt-BR", {
            hour: "2-digit",
            minute: "2-digit"
        });
    }
    if (elementos.currentDate) {
        elementos.currentDate.textContent = agora.toLocaleDateString("pt-BR", {
            weekday: "short",
            day: "2-digit",
            month: "short",
            year: "numeric"
        });
    }
}

function formatarDataHora(isoString) {
    if (!isoString) return "--";
    const data = new Date(isoString);
    if (Number.isNaN(data.getTime())) return String(isoString);
    return data.toLocaleString("pt-BR", {
        day: "2-digit",
        month: "2-digit",
        hour: "2-digit",
        minute: "2-digit"
    });
}

function exibirErro(elementos, mensagem) {
    if (!elementos.errorBanner) return;
    elementos.errorBanner.textContent = mensagem;
    elementos.errorBanner.hidden = false;
}

function exibirErroVoz(elementos, mensagem) {
    if (!elementos.voiceError) return;
    if (!mensagem) {
        elementos.voiceError.textContent = "";
        elementos.voiceError.hidden = true;
        return;
    }
    elementos.voiceError.textContent = mensagem;
    elementos.voiceError.hidden = false;
}

function atualizarBotaoEnvioVoz(elementos) {
    if (!elementos.voiceSendButton) return;
    const autoEnviar = Boolean(elementos.voiceAutoSend?.checked);
    const temTexto = Boolean(elementos.messageInput?.value.trim());

    elementos.voiceSendButton.hidden = autoEnviar || !temTexto;
    elementos.voiceSendButton.disabled = autoEnviar || !temTexto || enviandoComando;
}

function atualizarTranscricaoVoz(elementos, { text, isFinal }) {
    if (elementos.voiceTranscript) {
        elementos.voiceTranscript.textContent = text || "Nenhuma fala capturada ainda.";
        elementos.voiceTranscript.classList.toggle(
            "voice-transcript--interim",
            Boolean(text) && !isFinal
        );
    }

    // Quando o envio automático está desligado, preenche o campo para revisão manual antes do envio.
    if (isFinal && text && !elementos.voiceAutoSend?.checked && elementos.messageInput) {
        elementos.messageInput.value = text;
        atualizarBotaoEnvioVoz(elementos);
        elementos.messageInput.focus();
    }
}

function limparErro(elementos) {
    if (!elementos.errorBanner) return;
    elementos.errorBanner.textContent = "";
    elementos.errorBanner.hidden = true;
}

function definirCarregamento(elementos, carregando) {
    enviandoComando = carregando;
    if (elementos.statusIndicator) {
        elementos.statusIndicator.hidden = !carregando;
    }
    if (elementos.sendButton) {
        elementos.sendButton.disabled = carregando;
    }
    if (elementos.messageInput) {
        elementos.messageInput.disabled = carregando;
    }
    atualizarBotaoEnvioVoz(elementos);
}

/**
 * Insere uma bolha no histórico (#chat-history) usando apenas textContent (proteção contra XSS).
 */
function adicionarMensagemNoHistorico(elementos, { role, content, responseType = null }) {
    if (!elementos.chatHistory) return;

    const item = document.createElement("div");
    const isUser = role === "user";
    item.classList.add("chat-message");
    item.classList.add(isUser ? "chat-message--user" : "chat-message--assistant");

    if (!isUser && responseType === "clarification") {
        item.classList.add("chat-message--clarification");
    }

    const meta = document.createElement("div");
    meta.classList.add("chat-message__meta");

    const autor = document.createElement("span");
    autor.textContent = isUser ? "Você" : "Atlas";
    meta.appendChild(autor);

    if (!isUser && responseType === "clarification") {
        const badge = document.createElement("span");
        badge.classList.add("chat-badge");
        badge.textContent = "Precisa de detalhes";
        meta.appendChild(badge);
    }

    const corpo = document.createElement("p");
    corpo.classList.add("chat-message__text");
    corpo.textContent = content || "";

    item.appendChild(meta);
    item.appendChild(corpo);
    elementos.chatHistory.appendChild(item);
    elementos.chatHistory.scrollTop = elementos.chatHistory.scrollHeight;
}

function salvarConversationId(conversationId) {
    if (!conversationId) return;
    currentConversationId = conversationId;
    localStorage.setItem(CONVERSATION_STORAGE_KEY, conversationId);
}

function limparConversaAtual(elementos) {
    pararVoz();
    currentConversationId = null;
    clearConversationId();
    if (elementos.chatHistory) {
        elementos.chatHistory.textContent = "";
    }
    if (elementos.assistantMessage) {
        elementos.assistantMessage.textContent = "Como posso ajudar?";
    }
    if (elementos.messageInput) {
        elementos.messageInput.value = "";
    }
    atualizarTranscricaoVoz(elementos, { text: "", isFinal: true });
    exibirErroVoz(elementos, "");
    atualizarBotaoEnvioVoz(elementos);
    limparErro(elementos);
}

/**
 * Busca lembretes em GET /reminders/get_all e atualiza o card de Lembretes.
 */
async function carregarLembretes(elementos) {
    if (!elementos.reminderText || !elementos.reminderTime) return;

    try {
        const lembretes = await buscarLembretes();

        if (elementos.remindersList) {
            elementos.remindersList.textContent = "";
        }

        if (!Array.isArray(lembretes) || lembretes.length === 0) {
            elementos.reminderText.textContent = "Nenhum lembrete";
            elementos.reminderTime.textContent = "--";
            return;
        }

        const ordenados = [...lembretes].sort(
            (a, b) => new Date(a.remind_at) - new Date(b.remind_at)
        );
        const proximo = ordenados.find((l) => !l.completed) || ordenados[0];

        elementos.reminderText.textContent = proximo.title;
        elementos.reminderTime.textContent = formatarDataHora(proximo.remind_at);

        if (elementos.remindersList) {
            for (const lembrete of ordenados.slice(0, 5)) {
                const li = document.createElement("li");
                li.classList.add("reminders-list__item");
                if (lembrete.completed) {
                    li.classList.add("reminders-list__item--completed");
                }

                const titulo = document.createElement("strong");
                titulo.textContent = lembrete.title;

                const horario = document.createElement("span");
                horario.classList.add("reminders-list__time");
                horario.textContent = formatarDataHora(lembrete.remind_at);

                li.appendChild(titulo);
                li.appendChild(horario);
                elementos.remindersList.appendChild(li);
            }
        }
    } catch (erro) {
        if (erro?.status !== 401) {
            exibirErro(elementos, erro?.message || "Não foi possível carregar os lembretes.");
        }
    }
}

/**
 * Restaura mensagens da conversa ativa caso `atlasConversationId` exista no localStorage.
 * Se a conversa não existir mais ou pertencer a outro usuário (404/403), reinicia o ID.
 */
async function carregarHistoricoConversa(elementos) {
    if (!currentConversationId) return;

    try {
        const mensagens = await buscarMensagensConversa(currentConversationId);
        if (!Array.isArray(mensagens) || mensagens.length === 0) return;

        for (const msg of mensagens) {
            adicionarMensagemNoHistorico(elementos, {
                role: msg.role,
                content: msg.content,
                responseType: msg.response_type
            });
        }

        const ultimaAtlas = [...mensagens].reverse().find((m) => m.role === "assistant");
        if (ultimaAtlas && elementos.assistantMessage) {
            elementos.assistantMessage.textContent = ultimaAtlas.content;
        }
    } catch (erro) {
        if (erro?.status === 404 || erro?.status === 403) {
            limparConversaAtual(elementos);
            return;
        }
        if (erro?.status !== 401) {
            exibirErro(elementos, erro?.message || "Não foi possível restaurar a conversa.");
        }
    }
}

/**
 * Pipeline único para comandos enviados por texto ou voz:
 * exibe turno do usuário -> chama POST /commands/ -> reage conforme `tipo` da resposta.
 */
async function processarComandoUsuario(elementos, textoBruto, { viaVoz = false } = {}) {
    const texto = (textoBruto || "").trim();
    if (!texto || enviandoComando) return;

    limparErro(elementos);
    adicionarMensagemNoHistorico(elementos, { role: "user", content: texto });
    definirCarregamento(elementos, true);

    try {
        const resposta = await enviaComandos(texto, currentConversationId);

        if (resposta?.conversation_id) {
            salvarConversationId(resposta.conversation_id);
        }

        const mensagemAtlas = resposta?.mensagem || "Comando processado.";
        adicionarMensagemNoHistorico(elementos, {
            role: "assistant",
            content: mensagemAtlas,
            responseType: resposta?.tipo || null
        });

        if (elementos.assistantMessage) {
            elementos.assistantMessage.textContent = mensagemAtlas;
        }

        // Para verbalizar respostas de texto também no futuro, remova o filtro `viaVoz`.
        if (viaVoz && mensagemAtlas) {
            falar(mensagemAtlas);
        }

        if (resposta?.tipo === "musica") {
            tocarMusica(resposta);
        } else if (resposta?.tipo === "lembrete") {
            await carregarLembretes(elementos);
        }
    } catch (erro) {
        const mensagemErro = erro?.message || "Não consegui executar esse comando.";
        exibirErro(elementos, mensagemErro);
        if (viaVoz) {
            falar(mensagemErro);
        }
    } finally {
        definirCarregamento(elementos, false);
        if (!viaVoz && elementos.messageInput) {
            elementos.messageInput.focus();
        }
    }
}

async function inicializarAplicacao() {
    const elementos = obterElementos();

    let autenticado = false;
    try {
        autenticado = await iniciar();
    } catch (erro) {
        exibirErro(
            elementos,
            erro?.message || "Não foi possível conectar ao servidor Atlas."
        );
        return;
    }

    if (!autenticado) return;

    atualizarRelogio(elementos);
    setInterval(() => atualizarRelogio(elementos), 1000);

    if (elementos.chatForm) {
        elementos.chatForm.addEventListener("submit", async (event) => {
            event.preventDefault();
            if (!elementos.messageInput || enviandoComando) return;

            const texto = elementos.messageInput.value.trim();
            if (!texto) return;

            elementos.messageInput.value = "";
            atualizarBotaoEnvioVoz(elementos);
            await processarComandoUsuario(elementos, texto, { viaVoz: false });
        });
    }

    if (elementos.messageInput) {
        elementos.messageInput.addEventListener("input", () => {
            atualizarBotaoEnvioVoz(elementos);
        });
    }

    if (elementos.voiceAutoSend) {
        elementos.voiceAutoSend.addEventListener("change", () => {
            atualizarBotaoEnvioVoz(elementos);
        });
    }

    if (elementos.voiceSendButton) {
        elementos.voiceSendButton.addEventListener("click", async () => {
            if (!elementos.messageInput || enviandoComando) return;

            const texto = elementos.messageInput.value.trim();
            if (!texto) return;

            elementos.messageInput.value = "";
            atualizarBotaoEnvioVoz(elementos);
            await processarComandoUsuario(elementos, texto, { viaVoz: true });
        });
    }

    if (elementos.newConversationButton) {
        elementos.newConversationButton.addEventListener("click", () => {
            limparConversaAtual(elementos);
            if (elementos.messageInput) {
                elementos.messageInput.focus();
            }
        });
    }

    if (elementos.logoutButton) {
        elementos.logoutButton.addEventListener("click", () => {
            pararVoz();
            logout();
        });
    }

    setOnVoiceStateChange((estado) => {
        if (elementos.voiceStatus && estado?.statusText) {
            elementos.voiceStatus.textContent = estado.statusText;
        }
        if (estado?.requestingPermission || estado?.listening) {
            exibirErroVoz(elementos, "");
        }
    });

    setOnVoiceError((mensagem) => {
        exibirErroVoz(elementos, mensagem);
    });

    setOnVoiceTranscriptChange((transcricao) => {
        atualizarTranscricaoVoz(elementos, transcricao);
    });

    setOnVoiceCommandHandler(async (textoVoz) => {
        if (!elementos.voiceAutoSend?.checked) {
            return;
        }
        if (enviandoComando) {
            exibirErroVoz(elementos, "Aguarde a resposta atual terminar antes de enviar novo comando.");
            return;
        }
        await processarComandoUsuario(elementos, textoVoz, { viaVoz: true });
    });

    inicializarVoz();
    atualizarBotaoEnvioVoz(elementos);

    await Promise.all([
        carregarHistoricoConversa(elementos),
        carregarLembretes(elementos)
    ]);
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", inicializarAplicacao);
} else {
    inicializarAplicacao();
}
