import pytest

import backend.app.core.dependencies as dependencies
from backend.app.ai.prompt_builder import PromptBuilder
from backend.app.ai.providers.fake import FakeAIProvider
from backend.app.ai.providers.parser import IAResponseParser
from backend.app.services.ai_service import AIService


def test_get_ai_service_seleciona_gemini_e_injeta_no_ai_service(monkeypatch):
    gemini_fake = FakeAIProvider()

    monkeypatch.setattr(dependencies, "GeminiAIProvider", lambda: gemini_fake)
    monkeypatch.setattr(dependencies, "DEFAULT_AI_PROVIDER", "gemini")

    ai_service = dependencies.get_ai_service()

    assert isinstance(ai_service, AIService)
    assert ai_service.provider is gemini_fake
    assert isinstance(ai_service.paser, IAResponseParser)
    assert isinstance(ai_service.prompt_builder, PromptBuilder)
    assert ai_service.prompt_builder.nomes_arquivos == ("AGENT.md", "CONTRATO_IA.md")


def test_get_ai_service_levanta_erro_quando_provedor_nao_registrado(monkeypatch):
    gemini_fake = FakeAIProvider()

    monkeypatch.setattr(dependencies, "GeminiAIProvider", lambda: gemini_fake)
    monkeypatch.setattr(dependencies, "DEFAULT_AI_PROVIDER", "provedor_inexistente")

    with pytest.raises(ValueError, match="provedor_inexistente"):
        dependencies.get_ai_service()
