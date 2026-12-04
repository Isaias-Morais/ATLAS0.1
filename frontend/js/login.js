// ============================================================================
// CONTROLADOR DA TELA DE LOGIN (frontend/js/login.js)
// Onde mexer:
// - Comportamento do formulário #login-form, feedback visual em #login-error
//   e redirecionamento pós-login para ./index.html.
// - Importa apenas auth.js (nunca api.js/music.js) para não carregar o player na tela de login.
// ============================================================================

import { checarTokenAtivo, fazerLogin } from "./auth.js";

const formulario = document.getElementById("login-form");
const emailInput = document.getElementById("email");
const passwordInput = document.getElementById("password");
const submitButton = document.getElementById("login-submit-button");
const loginError = document.getElementById("login-error");

function exibirErroLogin(mensagem) {
    if (!loginError) return;
    loginError.textContent = mensagem;
    loginError.hidden = false;
}

function limparErroLogin() {
    if (!loginError) return;
    loginError.textContent = "";
    loginError.hidden = true;
}

function definirEstadoEnvio(enviando) {
    if (!submitButton) return;
    submitButton.disabled = enviando;
    submitButton.textContent = enviando ? "Entrando..." : "Entrar";
}

// Se o usuário já tiver um token válido no localStorage, vai direto para a interface principal.
(async () => {
    const sessaoAtiva = await checarTokenAtivo();
    if (sessaoAtiva) {
        window.location.href = "./index.html";
    }
})();

if (formulario) {
    formulario.addEventListener("submit", async (event) => {
        event.preventDefault();
        limparErroLogin();

        const email = emailInput ? emailInput.value.trim() : "";
        const password = passwordInput ? passwordInput.value : "";

        if (!email || !password) {
            exibirErroLogin("Informe seu e-mail e senha.");
            return;
        }

        definirEstadoEnvio(true);

        try {
            await fazerLogin(email, password);
            window.location.href = "./index.html";
        } catch (error) {
            exibirErroLogin(error?.message || "Não foi possível realizar o login.");
            definirEstadoEnvio(false);
        }
    });
}
