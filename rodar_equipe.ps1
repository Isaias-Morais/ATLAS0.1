# rodar_equipe.ps1
$maxTentativas = 3
$tentativa = 1

while ($tentativa -le $maxTentativas) {
    Write-Host "`n==========================================" -ForegroundColor Cyan
    Write-Host " CICLO DE EXECUCAO $tentativa DE $maxTentativas" -ForegroundColor Cyan
    Write-Host "==========================================" -ForegroundColor Cyan

    # 1. CODER: Usa Antigravity (configure o modelo padrao dele para Gemini Carbon/Argon para poupar Claude)
    Write-Host "`n[1/3] Coder (Antigravity agy) implementando..." -ForegroundColor Yellow
    agy "Siga estritamente as instrucoes em .agents/02_CODER.md"

    # 2. TESTER: Usa OpenCode com modelo gratuito (ex: DeepSeek ou GLM)
    Write-Host "`n[2/3] Tester (OpenCode Free) criando e rodando testes..." -ForegroundColor Yellow
    opencode run "Siga estritamente as instrucoes em .agents/03_TESTER.md"

    # PORTAO DE QUALIDADE DETERMINISTICO (Nao gasta creditos)
    Write-Host "`n[PORTAO] Validando pytest no terminal..." -ForegroundColor Magenta
    python -m pytest
    if ($LASTEXITCODE -ne 0) {
        Write-Host "FALHA NO PYTEST: Devolvendo ao Coder sem gastar creditos do Revisor!" -ForegroundColor Red
        "VEREDITO: REPROVADO (Falha na execucao do pytest. Corrija os erros antes da revisao.)" | Set-Content ".agents/STATUS.md"
        $tentativa++
        continue
    }

    # 3. REVISOR: Usa Codex CLI em modo leitura/auditoria apenas quando os testes ja passaram
    Write-Host "`n[3/3] Revisor (Codex CLI) auditando conformidade com o ChatGPT..." -ForegroundColor Yellow
    codex exec --sandbox read-only "Siga estritamente as instrucoes em .agents/04_REVISOR.md"

    # Verifica o veredito final
    $status = Get-Content ".agents/STATUS.md" -Raw
    if ($status -match "VEREDITO:\s*APROVADO") {
        Write-Host "`nSUCESSO! Codigo aprovado pelo Revisor conforme a especificacao do ChatGPT." -ForegroundColor Green
        break
    }

    Write-Host "`nREPROVADO PELO REVISOR: Iniciando novo ciclo de correcao..." -ForegroundColor Red
    $tentativa++
}

if ($tentativa -gt $maxTentativas) {
    Write-Host "`nLimite de tentativas atingido. Verifique .agents/STATUS.md para detalhes." -ForegroundColor Red
}
