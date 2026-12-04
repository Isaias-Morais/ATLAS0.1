// ============================================================================
// CONTROLADOR DA TELA DE CADASTRO (frontend/js/register.js)
// Onde mexer:
// - Validação de formulário (#register-form), atualização visual de #password-rules
//   em tempo real, cadastro via POST /users/ (`fazerCadastro`) e auto-login.
// - Importa apenas auth.js (nunca api.js/music.js) para não carregar o player na tela de cadastro.
// ============================================================================

import {
    checarTokenAtivo,
    fazerCadastro,
    fazerLogin,
    validarSenhaForte
} from "./auth.js";

const formulario = document.getElementById("register-form");
const nameInput = document.getElementById("name");
const emailInput = document.getElementById("email");
const passwordInput = document.getElementById("password");
const confirmPasswordInput = document.getElementById("confirm-password");
const passwordRulesList = document.getElementById("password-rules");
const submitButton = document.getElementById("register-submit-button");
const registerError = document.getElementById("register-error");
const registerSuccess = document.getElementById("register-success");

function exibirErroCadastro(mensagem) {
    if (!registerError) return;
    registerError.textContent = mensagem;
    registerError.hidden = false;
}

function limparMensagens() {
    if (registerError) {
        registerError.textContent = "";
        registerError.hidden = true;
    }
    if (registerSuccess) {
        registerSuccess.textContent = "";
        registerSuccess.hidden = true;
    }
}

function exibirSucessoCadastro(mensagem) {
    if (!registerSuccess) return;
    registerSuccess.textContent = mensagem;
    registerSuccess.hidden = false;
}

function definirEstadoEnvio(enviando) {
    if (!submitButton) return;
    submitButton.disabled = enviando;
    submitButton.textContent = enviando ? "Criando conta..." : "Criar conta";
}

function atualizarRegrasSenha(senha) {
    const resultado = validarSenhaForte(senha);
    if (!passwordRulesList) return resultado;

    const itens = passwordRulesList.querySelectorAll("li[data-rule]");
    for (const item of itens) {
        const chave = item.getAttribute("data-rule");
        const cumprida = Boolean(chave && resultado.criterios[chave]);
        item.classList.toggle("rule--valid", cumprida);
        item.classList.toggle("rule--invalid", !cumprida);
    }

    return resultado;
}

// Se já existir sessão válida no localStorage, redireciona direto para a interface principal.
(async () => {
    const sessaoAtiva = await checarTokenAtivo();
    if (sessaoAtiva) {
        window.location.href = "./index.html";
    }
})();

if (passwordInput) {
    atualizarRegrasSenha(passwordInput.value || "");
    passwordInput.addEventListener("input", () => {
        atualizarRegrasSenha(passwordInput.value);
    });
}

if (formulario) {
    formulario.addEventListener("submit", async (event) => {
        event.preventDefault();
        limparMensagens();

        const name = nameInput ? nameInput.value.trim() : "";
        const email = emailInput ? emailInput.value.trim().toLowerCase() : "";
        const password = passwordInput ? passwordInput.value : "";
        const confirmPassword = confirmPasswordInput ? confirmPasswordInput.value : "";

        if (!name) {
            exibirErroCadastro("Informe seu nome.");
            return;
        }

        if (!email || !emailInput?.checkValidity()) {
            exibirErroCadastro("Informe um e-mail válido.");
            return;
        }

        const validacaoSenha = atualizarRegrasSenha(password);
        if (!validacaoSenha.valida) {
            exibirErroCadastro(
                `A senha deve conter: ${validacaoSenha.mensagensFaltantes.join(", ")}.`
            );
            return;
        }

        if (password !== confirmPassword) {
            exibirErroCadastro("As senhas não coincidem.");
            return;
        }

        definirEstadoEnvio(true);

        try {
            await fazerCadastro(name, email, password);
            exibirSucessoCadastro("Conta criada com sucesso! Entrando...");

            try {
                await fazerLogin(email, password);
                window.location.href = "./index.html";
            } catch {
                // Fallback seguro caso o auto-login falhe após criação bem-sucedida da conta.
                window.location.href = "./login.html";
            }
        } catch (error) {
            exibirErroCadastro(error?.message || "Não foi possível criar a conta.");
            definirEstadoEnvio(false);
        }
    });
}
