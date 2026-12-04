// ============================================================================
// RECONHECIMENTO E SÍNTESE DE VOZ NO NAVEGADOR (frontend/js/voice.js)
// Onde mexer:
// - Palavra de ativação ("atlas") e idioma (`pt-BR`) em `reconhecimento.onresult`.
// - `setOnVoiceCommandHandler(fn)` conecta comandos de voz ao pipeline visual
//   de js/script.js (exibindo no histórico, status e enviando via POST /commands/).
// - Compatibilidade: faz feature detection da Web Speech API para não quebrar
//   em navegadores sem suporte (ex.: Firefox).
// ============================================================================

const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition || null;

let reconhecimento = null;
let estaOuvindo = false;
let atlasAtivo = false;
let processando = false;
let onVoiceCommandHandler = null;

/**
 * Registra o callback executado quando um comando por voz é capturado.
 */
export function setOnVoiceCommandHandler(handler) {
    onVoiceCommandHandler = typeof handler === "function" ? handler : null;
}

/**
 * Sintetiza resposta em áudio quando `speechSynthesis` está disponível no navegador.
 */
export function falar(texto) {
    if (!("speechSynthesis" in window) || !texto) return;

    const fala = new SpeechSynthesisUtterance(texto);
    fala.lang = "pt-BR";

    fala.onend = () => {
        if (!processando && atlasAtivo) {
            iniciarEscuta();
        }
    };

    window.speechSynthesis.speak(fala);
}

function atualizarBotaoVoz(suportado) {
    const botao = document.getElementById("listen-button");
    if (!botao) return;

    if (!suportado) {
        botao.disabled = true;
        botao.classList.remove("is-listening");
        botao.textContent = "Voz indisponível neste navegador";
        return;
    }

    botao.disabled = false;
    botao.classList.toggle("is-listening", estaOuvindo);
    botao.textContent = estaOuvindo ? "Ouvindo... (clique para parar)" : "Pronto para ouvir";
}

function iniciarEscuta() {
    if (!reconhecimento || estaOuvindo) return;

    try {
        reconhecimento.start();
    } catch {
        // Ignora InvalidStateError se o navegador já estiver em transição de estado.
    }
}

function pararEscuta() {
    if (!reconhecimento || !estaOuvindo) return;

    try {
        reconhecimento.stop();
    } catch {
        estaOuvindo = false;
        atualizarBotaoVoz(true);
    }
}

async function executarComandoVoz(texto) {
    processando = true;

    try {
        if (onVoiceCommandHandler) {
            await onVoiceCommandHandler(texto);
        }
    } catch (erro) {
        console.error("Erro ao processar comando de voz:", erro);
        falar("Não consegui executar esse comando.");
    } finally {
        atlasAtivo = false;
        processando = false;
        atualizarBotaoVoz(true);
    }
}

/**
 * Configura eventos da Web Speech API e vincula o botão #listen-button.
 * Não inicia microfone automaticamente sem interação do usuário.
 */
export function inicializarVoz() {
    if (!SpeechRecognition) {
        atualizarBotaoVoz(false);
        return;
    }

    reconhecimento = new SpeechRecognition();
    reconhecimento.lang = "pt-BR";
    reconhecimento.continuous = true;
    reconhecimento.interimResults = false;

    reconhecimento.onstart = () => {
        estaOuvindo = true;
        atualizarBotaoVoz(true);
    };

    reconhecimento.onend = () => {
        estaOuvindo = false;
        atualizarBotaoVoz(true);
    };

    reconhecimento.onerror = (event) => {
        console.error("Erro no reconhecimento de voz:", event?.error);
        estaOuvindo = false;
        atlasAtivo = false;
        atualizarBotaoVoz(true);
    };

    reconhecimento.onresult = async (event) => {
        const indice = event.results.length - 1;
        const resultado = event.results[indice];
        if (!resultado || !resultado.isFinal) return;

        const texto = resultado[0].transcript.toLowerCase().trim();
        if (!texto) return;

        if (!atlasAtivo) {
            if (texto === "atlas" || texto.startsWith("atlas ")) {
                atlasAtivo = true;
                const comando = texto.replace(/^atlas[\s,]*/, "").trim();
                pararEscuta();

                if (comando) {
                    await executarComandoVoz(comando);
                } else {
                    falar("Pode falar");
                }
            }
            return;
        }

        pararEscuta();
        await executarComandoVoz(texto);
    };

    const botao = document.getElementById("listen-button");
    if (botao) {
        botao.addEventListener("click", () => {
            if (estaOuvindo) {
                atlasAtivo = false;
                pararEscuta();
            } else {
                iniciarEscuta();
            }
        });
    }

    atualizarBotaoVoz(true);
}
