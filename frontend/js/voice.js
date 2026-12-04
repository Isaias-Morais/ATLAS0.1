// ============================================================================
// RECONHECIMENTO (STT) E SÍNTESE DE VOZ (TTS) NO NAVEGADOR (frontend/js/voice.js)
// Onde mexer:
// - Idioma (`pt-BR`) e política de `continuous` (desktop vs Android Chrome) em `criarInstanciaReconhecimento()`.
// - Prefixos opcionais da palavra de ativação ("atlas") em `limparPrefixoAtlas()`.
// - Callbacks integrados por `frontend/js/script.js`:
//   - `setOnVoiceCommandHandler(fn)`: recebe comando final para envio ao backend.
//   - `setOnVoiceTranscriptChange(fn)`: recebe `{ text, isFinal }` em tempo real.
//   - `setOnVoiceStateChange(fn)`: recebe `{ supported, listening, requestingPermission, statusText }`.
//   - `setOnVoiceError(fn)`: recebe mensagens claras em português sem `alert()`/`innerHTML`.
// - Compatibilidade: verifica `SpeechRecognition`, `window.isSecureContext` e `getUserMedia`.
// ============================================================================

const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition || null;

let reconhecimento = null;
let estaOuvindo = false;
let solicitandoPermissao = false;
let paradaManual = false;
let processando = false;
let houveErroVoz = false;
let transcricaoFinalAcumulada = "";

let onVoiceCommandHandler = null;
let onVoiceTranscriptChange = null;
let onVoiceStateChange = null;
let onVoiceError = null;

function isAndroidDevice() {
    return /Android/i.test(navigator.userAgent || "");
}

function limparPrefixoAtlas(texto) {
    return texto.replace(/^atlas[\s,.:!?-]+/i, "").trim();
}

function emitirEstado(statusText) {
    const suportado = Boolean(SpeechRecognition);
    const botao = document.getElementById("listen-button");

    if (botao) {
        if (!suportado) {
            botao.disabled = true;
            botao.classList.remove("is-listening");
            botao.setAttribute("aria-pressed", "false");
            botao.textContent = "Voz indisponível neste navegador";
        } else {
            botao.disabled = solicitandoPermissao;
            botao.classList.toggle("is-listening", estaOuvindo);
            botao.setAttribute("aria-pressed", String(estaOuvindo));

            if (solicitandoPermissao) {
                botao.textContent = "Solicitando microfone...";
            } else if (estaOuvindo) {
                botao.textContent = "Ouvindo... (clique para parar)";
            } else {
                botao.textContent = "Pronto para ouvir";
            }
        }
    }

    if (onVoiceStateChange) {
        onVoiceStateChange({
            supported: suportado,
            listening: estaOuvindo,
            requestingPermission: solicitandoPermissao,
            statusText
        });
    }
}

function emitirTranscricao(text, isFinal) {
    if (onVoiceTranscriptChange) {
        onVoiceTranscriptChange({ text, isFinal });
    }
}

function emitirErro(mensagem) {
    houveErroVoz = Boolean(mensagem);
    if (onVoiceError) {
        onVoiceError(mensagem || "");
    }
}

function mapearErroGetUserMedia(erro) {
    const nome = erro?.name || "";

    switch (nome) {
        case "NotAllowedError":
        case "PermissionDeniedError":
            return "Permissão do microfone negada. Autorize o acesso ao microfone nas configurações do navegador.";
        case "NotFoundError":
        case "DevicesNotFoundError":
            return "Nenhum microfone foi encontrado neste dispositivo.";
        case "NotReadableError":
        case "TrackStartError":
            return "O microfone está ocupado ou não pôde ser iniciado. Feche outros apps usando áudio e tente novamente.";
        case "SecurityError":
            return "Acesso ao microfone bloqueado por segurança. Utilize HTTPS ou localhost.";
        default:
            return "Não foi possível acessar o microfone neste dispositivo.";
    }
}

function mapearErroReconhecimento(codigo) {
    switch (codigo) {
        case "not-allowed":
        case "service-not-allowed":
            return "Permissão de reconhecimento de voz negada pelo navegador ou sistema.";
        case "no-speech":
            return "Nenhuma fala foi detectada. Tente falar mais próximo do microfone.";
        case "audio-capture":
            return "Falha ao capturar áudio do microfone. Verifique se o dispositivo está ativo.";
        case "network":
            return "Erro de rede durante o reconhecimento de voz. Verifique sua conexão.";
        case "language-not-supported":
            return "O idioma pt-BR não é suportado pelo reconhecimento de voz deste navegador.";
        case "aborted":
            return "Reconhecimento de voz interrompido.";
        default:
            return "Erro inesperado no reconhecimento de voz. Tente novamente.";
    }
}

/**
 * Registra o callback executado quando uma fala final é reconhecida.
 */
export function setOnVoiceCommandHandler(handler) {
    onVoiceCommandHandler = typeof handler === "function" ? handler : null;
}

/**
 * Registra o callback para transcrição parcial/final em tempo real ({ text, isFinal }).
 */
export function setOnVoiceTranscriptChange(handler) {
    onVoiceTranscriptChange = typeof handler === "function" ? handler : null;
}

/**
 * Registra o callback de estado do microfone ({ supported, listening, requestingPermission, statusText }).
 */
export function setOnVoiceStateChange(handler) {
    onVoiceStateChange = typeof handler === "function" ? handler : null;
}

/**
 * Registra o callback para exibição de erros de microfone/reconhecimento na interface.
 */
export function setOnVoiceError(handler) {
    onVoiceError = typeof handler === "function" ? handler : null;
}

/**
 * Sintetiza resposta em áudio com `speechSynthesis`.
 * Pausa o reconhecimento antes de falar e cancela falas pendentes para evitar conflito TTS/STT.
 */
export function falar(texto, { retomarEscuta = false } = {}) {
    if (!("speechSynthesis" in window) || !texto) return;

    if (estaOuvindo) {
        paradaManual = true;
        pararEscutaInterno();
    }

    try {
        window.speechSynthesis.cancel();
    } catch {
        // Ignora erro caso speechSynthesis não tenha fila ativa.
    }

    const fala = new SpeechSynthesisUtterance(texto);
    fala.lang = "pt-BR";

    fala.onend = () => {
        if (retomarEscuta && !processando && !houveErroVoz) {
            iniciarFluxoEscuta();
        }
    };

    window.speechSynthesis.speak(fala);
}

/**
 * Interrompe imediatamente reconhecimento de voz e fala em andamento.
 */
export function pararVoz() {
    paradaManual = true;
    pararEscutaInterno();

    if ("speechSynthesis" in window) {
        try {
            window.speechSynthesis.cancel();
        } catch {
            // Ignora falha ao cancelar síntese.
        }
    }
}

function pararEscutaInterno() {
    if (!reconhecimento || !estaOuvindo) return;

    try {
        reconhecimento.stop();
    } catch {
        estaOuvindo = false;
        emitirEstado("Pronto para ouvir");
    }
}

async function solicitarPermissaoMicrofone() {
    if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== "function") {
        return true;
    }

    solicitandoPermissao = true;
    emitirEstado("Solicitando acesso ao microfone...");

    let stream = null;
    try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        return true;
    } catch (erro) {
        emitirErro(mapearErroGetUserMedia(erro));
        return false;
    } finally {
        // Encerra imediatamente todas as trilhas para liberar o dispositivo antes do SpeechRecognition.
        if (stream && typeof stream.getTracks === "function") {
            for (const track of stream.getTracks()) {
                track.stop();
            }
        }
        solicitandoPermissao = false;
    }
}

async function executarComandoVoz(texto) {
    processando = true;
    emitirEstado("Processando fala...");

    try {
        if (onVoiceCommandHandler) {
            await onVoiceCommandHandler(texto);
        }
    } catch (erro) {
        console.error("Erro ao processar comando de voz:", erro);
        falar("Não consegui executar esse comando.");
    } finally {
        processando = false;
        emitirEstado("Pronto para ouvir");
    }
}

function criarInstanciaReconhecimento() {
    const instancia = new SpeechRecognition();
    instancia.lang = "pt-BR";
    instancia.interimResults = true;
    // Em Android Chrome, `continuous = true` costuma duplicar resultados ou gerar loops no onend;
    // usar 1 captura limpa por clique no Android garante estabilidade.
    instancia.continuous = !isAndroidDevice();

    instancia.onstart = () => {
        estaOuvindo = true;
        paradaManual = false;
        houveErroVoz = false;
        transcricaoFinalAcumulada = "";
        emitirErro("");
        emitirEstado("Ouvindo em português...");
    };

    instancia.onend = () => {
        estaOuvindo = false;
        transcricaoFinalAcumulada = "";
        if (!processando && !solicitandoPermissao) {
            emitirEstado("Pronto para ouvir");
        }
    };

    instancia.onerror = (event) => {
        const codigo = event?.error || "";
        estaOuvindo = false;

        if (codigo === "aborted" && paradaManual) {
            paradaManual = false;
            emitirEstado("Pronto para ouvir");
            return;
        }

        const mensagem = mapearErroReconhecimento(codigo);
        emitirErro(mensagem);
        emitirEstado("Pronto para ouvir");
    };

    instancia.onresult = async (event) => {
        let novoFinal = "";
        let parcial = "";

        for (let i = event.resultIndex; i < event.results.length; i += 1) {
            const resultado = event.results[i];
            if (!resultado || !resultado[0]) continue;

            const trecho = resultado[0].transcript.trim();
            if (!trecho) continue;

            if (resultado.isFinal) {
                novoFinal = novoFinal ? `${novoFinal} ${trecho}` : trecho;
            } else {
                parcial = parcial ? `${parcial} ${trecho}` : trecho;
            }
        }

        if (novoFinal) {
            transcricaoFinalAcumulada = transcricaoFinalAcumulada
                ? `${transcricaoFinalAcumulada} ${novoFinal}`
                : novoFinal;
        }

        // Enquanto houver fala intermediária em andamento, exibe prévia em tempo real.
        if (parcial) {
            const previa = transcricaoFinalAcumulada
                ? `${transcricaoFinalAcumulada} ${parcial}`
                : parcial;
            emitirTranscricao(previa.trim(), false);
            return;
        }

        if (!novoFinal) return;

        const textoBruto = transcricaoFinalAcumulada.trim();
        transcricaoFinalAcumulada = "";
        if (!textoBruto) return;

        // Se o usuário falar apenas a palavra de ativação "atlas", convida a falar o comando.
        if (/^atlas$/i.test(textoBruto)) {
            emitirTranscricao("atlas", false);
            paradaManual = true;
            pararEscutaInterno();
            emitirEstado("Pode falar...");
            falar("Pode falar", { retomarEscuta: true });
            return;
        }

        const comandoLimpo = limparPrefixoAtlas(textoBruto);
        if (!comandoLimpo) return;

        emitirTranscricao(comandoLimpo, true);
        paradaManual = true;
        pararEscutaInterno();
        await executarComandoVoz(comandoLimpo);
    };

    return instancia;
}

async function iniciarFluxoEscuta() {
    if (!SpeechRecognition || estaOuvindo || solicitandoPermissao) return;

    emitirErro("");

    if (!window.isSecureContext) {
        emitirErro(
            "O microfone exige contexto seguro (HTTPS ou localhost). Se estiver no tablet via IP LAN (http://192.168...), use HTTPS ou configure adb reverse."
        );
        emitirEstado("Microfone bloqueado fora de HTTPS/localhost");
        return;
    }

    const permitido = await solicitarPermissaoMicrofone();
    if (!permitido) {
        emitirEstado("Pronto para ouvir");
        return;
    }

    if (!reconhecimento) {
        reconhecimento = criarInstanciaReconhecimento();
    }

    try {
        reconhecimento.start();
    } catch {
        // Caso o navegador mantenha estado preso na instância anterior, recria e tenta iniciar.
        try {
            reconhecimento = criarInstanciaReconhecimento();
            reconhecimento.start();
        } catch {
            estaOuvindo = false;
            emitirErro("Não foi possível iniciar o reconhecimento de voz.");
            emitirEstado("Pronto para ouvir");
        }
    }
}

/**
 * Configura o controle de voz no botão #listen-button.
 * Nunca inicia o microfone automaticamente sem interação do usuário.
 */
export function inicializarVoz() {
    if (!SpeechRecognition) {
        emitirEstado("Voz indisponível neste navegador");
        emitirErro(
            "Este navegador não suporta reconhecimento de voz (Web Speech API). Use o campo de texto ou Chrome/Edge."
        );
        return;
    }

    reconhecimento = criarInstanciaReconhecimento();

    const botao = document.getElementById("listen-button");
    if (botao) {
        botao.addEventListener("click", async () => {
            if (estaOuvindo) {
                paradaManual = true;
                pararEscutaInterno();
            } else {
                await iniciarFluxoEscuta();
            }
        });
    }

    emitirEstado("Pronto para ouvir");
}
