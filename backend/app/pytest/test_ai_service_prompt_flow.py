"""
Testa o caminho dos dados no AIService usando apenas componentes reais
(exceto o provedor, que é o FakeAIProvider):

    AGENT.md + CONTRATO_IA.md -> PromptBuilder -> AIService
        -> FakeAIProvider (registra last_prompt) -> IAResponseParser

O conteúdo esperado é lido diretamente do disco, de forma independente do
PromptBuilder, para que o teste não apenas repita a lógica que está testando.
"""

import os
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from backend.app.ai.prompt_builder import BASE_DIR, PromptBuilder
from backend.app.ai.providers.fake import FakeAIProvider
from backend.app.ai.providers.parser import IAResponseParser
from backend.app.schemas.ai_interpretation_schema import Interpretation_AI
from backend.app.services.ai_service import AIService

DOCUMENTOS = ("AGENT.md", "CONTRATO_IA.md")
MENSAGEM_USUARIO = "Quais lembretes eu tenho para amanhã?"
RELOGIO_FIXO = datetime(2026, 12, 3, 20, 30, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))


def ler_documento(nome_arquivo: str) -> str:
    """Lê o documento direto do disco, sem passar pelo PromptBuilder."""
    caminho = os.path.join(BASE_DIR, nome_arquivo)
    with open(caminho, "r", encoding="utf-8") as f:
        return f.read()


@pytest.fixture
def fake_provider():
    return FakeAIProvider()


@pytest.fixture
def ai_service(fake_provider):
    return AIService(
        provider=fake_provider,
        paser=IAResponseParser(),
        prompt_builder=PromptBuilder(*DOCUMENTOS),
        timezone_name="America/Sao_Paulo",
        clock=lambda: RELOGIO_FIXO,
    )


@pytest.mark.asyncio
async def test_prompt_contem_conteudo_integral_dos_dois_documentos(
    ai_service, fake_provider
):
    await ai_service.generate(MENSAGEM_USUARIO)

    prompt_recebido = fake_provider.last_prompt
    assert prompt_recebido is not None

    for nome_arquivo in DOCUMENTOS:
        conteudo = ler_documento(nome_arquivo)

        # Garante que o documento não está vazio (senão o "in" seria trivial)
        assert conteudo.strip(), f"{nome_arquivo} está vazio"

        # Cabeçalho do documento e conteúdo integral presentes no prompt
        assert f"# Documento: {nome_arquivo}\n\n{conteudo}" in prompt_recebido


@pytest.mark.asyncio
async def test_prompt_contem_mensagem_original_do_usuario(
    ai_service, fake_provider
):
    await ai_service.generate(MENSAGEM_USUARIO)

    prompt_recebido = fake_provider.last_prompt

    assert MENSAGEM_USUARIO in prompt_recebido
    # A mensagem do usuário fecha o prompt, logo após o seu rótulo
    assert prompt_recebido.endswith(
        f"Mensagem do usuário:\n\n{MENSAGEM_USUARIO}"
    )


@pytest.mark.asyncio
async def test_prompt_recebido_corresponde_exatamente_a_estrutura_esperada(
    ai_service, fake_provider
):
    await ai_service.generate(MENSAGEM_USUARIO)

    # Reconstrói, a partir do disco, a estrutura documentada:
    # PromptBuilder: "# Documento: <nome>\n\n<conteudo>" unidos por "\n\n---\n\n"
    instrucoes_esperadas = "\n\n---\n\n".join(
        f"# Documento: {nome}\n\n{ler_documento(nome)}" for nome in DOCUMENTOS
    )
    contexto_temporal_esperado = (
        "Contexto temporal atual:\n"
        "- Data atual: 2026-12-03 (quinta-feira)\n"
        "- Horário atual: 20:30:00\n"
        "- Data e hora ISO: 2026-12-03T20:30:00-03:00\n"
        "- Fuso horário: America/Sao_Paulo"
    )
    # AIService: instruções + contexto temporal + mensagem do usuário
    prompt_esperado = (
        f"Instruções do Atlas:\n\n{instrucoes_esperadas}\n\n"
        f"{contexto_temporal_esperado}\n\n"
        f"Mensagem do usuário:\n\n{MENSAGEM_USUARIO}"
    )

    assert fake_provider.last_prompt == prompt_esperado


@pytest.mark.asyncio
async def test_prompt_inclui_contexto_temporal_completo(ai_service, fake_provider):
    await ai_service.generate(MENSAGEM_USUARIO)

    prompt_recebido = fake_provider.last_prompt
    assert "Contexto temporal atual:" in prompt_recebido
    assert "2026-12-03 (quinta-feira)" in prompt_recebido
    assert "20:30:00" in prompt_recebido
    assert "2026-12-03T20:30:00-03:00" in prompt_recebido
    assert "America/Sao_Paulo" in prompt_recebido


@pytest.mark.asyncio
async def test_parser_retorna_interpretacao_esperada(ai_service):
    resultado = await ai_service.generate(MENSAGEM_USUARIO)

    assert isinstance(resultado, Interpretation_AI)
    assert resultado.type == "conversation"
    assert resultado.message == "Olá! Como posso ajudar?"
    assert resultado.command is None
