// ============================================================================
// INTEGRAÇÃO COM O PLAYER DO YOUTUBE (frontend/js/music.js)
// Onde mexer:
// - Ciclo de vida do YT.Player no elemento #youtube-player.
// - `pendingVideoId` garante que comandos de música recebidos antes do `onReady`
//   sejam reproduzidos assim que o iframe estiver pronto (evita race condition).
// ============================================================================

let player = null;
let playerReady = false;
let pendingVideoId = null;

/**
 * Reproduz um vídeo retornado pelo backend (`CommandResponse.musica_id.video_id`).
 * Se o player ainda estiver inicializando, guarda `pendingVideoId` para tocar no `onReady`.
 */
export function tocarMusica(dados) {
    const musicaId = dados?.musica_id?.video_id;

    if (!musicaId || typeof musicaId !== "string") {
        throw new Error("ID da música não foi fornecido ou é inválido.");
    }

    // Guarda defensiva caso o módulo seja carregado em uma página sem #youtube-player.
    if (!document.getElementById("youtube-player")) {
        return;
    }

    if (!player || !playerReady) {
        pendingVideoId = musicaId;
        return;
    }

    player.loadVideoById(musicaId);
}

function inicializarPlayer() {
    if (player) return;
    if (!document.getElementById("youtube-player")) return;
    if (!window.YT || !window.YT.Player) return;

    player = new YT.Player("youtube-player", {
        playerVars: {
            origin: window.location.origin
        },
        events: {
            onError: (event) => {
                console.error("Erro no player do YouTube:", event?.data);
            },
            onReady: (event) => {
                playerReady = true;
                if (pendingVideoId) {
                    const videoToLoad = pendingVideoId;
                    pendingVideoId = null;
                    event.target.loadVideoById(videoToLoad);
                }
            }
        }
    });
}

// A API externa do YouTube invoca window.onYouTubeIframeAPIReady quando finaliza o carregamento.
window.onYouTubeIframeAPIReady = inicializarPlayer;

// Caso o script externo já tenha carregado antes deste módulo ES executar, inicializa imediatamente.
if (window.YT && window.YT.Player) {
    inicializarPlayer();
}
