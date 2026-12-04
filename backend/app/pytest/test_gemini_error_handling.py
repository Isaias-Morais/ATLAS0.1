import asyncio
import os
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from google.genai import types

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")

import backend.app.ai.prompt_builder as prompt_builder_module
import backend.app.ai.providers.gemini as gemini_module
import backend.app.core.dependencies as dependencies
import backend.app.routes.command_routes as command_routes
from backend.app.ai.exceptions import (
    AIAuthenticationError,
    AIConfigurationError,
    AIInvalidResponseError,
    AIProviderUnavailableError,
    AIRateLimitError,
    AITimeoutError,
)
from backend.app.ai.prompt_builder import AgenteSnapshot, PromptBuilder
from backend.app.ai.providers.base import BaseAIProvider
from backend.app.ai.providers.fake import FakeAIProvider
from backend.app.ai.providers.gemini import GeminiAIProvider
from backend.app.ai.providers.parser import IAResponseParser
from backend.app.ai.temporal_context import build_temporal_context
from backend.app.database.connection import get_db
from backend.app.security.auth import get_current_user_id
from backend.app.services.ai_service import AIService


class _FakeModels:
    def __init__(self, handler):
        self._handler = handler
        self.last_call = None

    async def generate_content(self, **kwargs):
        self.last_call = kwargs
        return await self._handler(**kwargs)


def _make_fake_client(handler):
    models = _FakeModels(handler)
    return SimpleNamespace(aio=SimpleNamespace(models=models)), models


class _StaticPromptBuilder:
    def __init__(self, instructions: str):
        self._instructions = instructions

    def create_snapshot(self):
        return AgenteSnapshot(instructions=self._instructions, version="a" * 64)


class _StubProvider(BaseAIProvider):
    def __init__(self, response_text: str):
        self._response_text = response_text

    async def generate(self, prompt: str) -> str:
        return self._response_text


def test_build_temporal_context_formata_fuso_sao_paulo():
    relogio = datetime(2026, 12, 3, 23, 15, 42, tzinfo=ZoneInfo("UTC"))
    texto = build_temporal_context(timezone_name="America/Sao_Paulo", now=relogio)

    assert "Contexto temporal atual:" in texto
    assert "- Data atual: 2026-12-03 (quinta-feira)" in texto
    assert "- Horário atual: 20:15:42" in texto
    assert "- Data e hora ISO: 2026-12-03T20:15:42-03:00" in texto
    assert "- Fuso horário: America/Sao_Paulo" in texto


def test_build_temporal_context_fallback_utc_quando_fuso_invalido():
    relogio = datetime(2026, 12, 3, 20, 0, 0)
    texto = build_temporal_context(timezone_name="Fuso/Inexistente", now=relogio)

    assert "- Fuso horário: UTC" in texto
    assert "2026-12-03T20:00:00+00:00" in texto


def test_prompt_builder_valida_arquivos_e_conteudo_vazio(tmp_path, monkeypatch):
    with pytest.raises(ValueError, match="ao menos um arquivo"):
        PromptBuilder()

    monkeypatch.setattr(prompt_builder_module, "BASE_DIR", str(tmp_path))
    (tmp_path / "VAZIO.md").write_text("   \n\t", encoding="utf-8")

    builder = PromptBuilder("VAZIO.md")
    with pytest.raises(ValueError, match="vazio"):
        builder.create_snapshot()


@pytest.mark.asyncio
async def test_ai_service_rejeita_instrucoes_vazias():
    service = AIService(
        provider=FakeAIProvider(),
        paser=IAResponseParser(),
        prompt_builder=_StaticPromptBuilder("   "),
    )

    with pytest.raises(AIConfigurationError, match="vazias"):
        await service.generate("Olá")


def test_get_ai_service_reutiliza_instancia_prompt_builder(monkeypatch):
    monkeypatch.setattr(dependencies, "GeminiAIProvider", lambda: FakeAIProvider())
    monkeypatch.setattr(dependencies, "DEFAULT_AI_PROVIDER", "gemini")

    s1 = dependencies.get_ai_service()
    s2 = dependencies.get_ai_service()

    assert s1.prompt_builder is s2.prompt_builder
    assert s1.prompt_builder.nomes_arquivos == ("AGENT.md", "CONTRATO_IA.md")


def test_gemini_provider_sem_chave_lanca_ai_configuration_error(monkeypatch):
    monkeypatch.setattr(gemini_module, "GEMINI_API_KEY", None)

    with pytest.raises(AIConfigurationError, match="GEMINI_API_KEY"):
        GeminiAIProvider(api_key="")


@pytest.mark.asyncio
async def test_gemini_provider_sucesso_usa_config_json():
    async def ok_handler(**kwargs):
        return SimpleNamespace(text='{"type": "conversation", "message": "Oi", "command": null}')

    client, models = _make_fake_client(ok_handler)
    provider = GeminiAIProvider(client=client, model="gemini-test", timeout=5.0)

    resposta = await provider.generate("teste")
    assert '"type": "conversation"' in resposta
    assert models.last_call["model"] == "gemini-test"
    assert models.last_call["contents"] == "teste"
    assert isinstance(models.last_call["config"], types.GenerateContentConfig)
    assert models.last_call["config"].response_mime_type == "application/json"


@pytest.mark.asyncio
async def test_gemini_provider_timeout_lanca_ai_timeout_error():
    async def slow_handler(**kwargs):
        await asyncio.sleep(0.2)
        return SimpleNamespace(text="{}")

    client, _ = _make_fake_client(slow_handler)
    provider = GeminiAIProvider(client=client, timeout=0.02)

    with pytest.raises(AITimeoutError, match="Tempo limite"):
        await provider.generate("teste")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status_code", "expected_exc"),
    [
        (401, AIAuthenticationError),
        (403, AIAuthenticationError),
        (429, AIRateLimitError),
        (500, AIProviderUnavailableError),
        (503, AIProviderUnavailableError),
    ],
)
async def test_gemini_provider_mapeia_api_error(status_code, expected_exc):
    async def error_handler(**kwargs):
        raise genai_errors.APIError(status_code, {"error": {"message": "falha"}})

    client, _ = _make_fake_client(error_handler)
    provider = GeminiAIProvider(client=client, timeout=5.0)

    with pytest.raises(expected_exc):
        await provider.generate("teste")


@pytest.mark.asyncio
async def test_gemini_provider_erro_rede_lanca_unavailable():
    async def network_handler(**kwargs):
        raise ConnectionError("sem rede")

    client, _ = _make_fake_client(network_handler)
    provider = GeminiAIProvider(client=client, timeout=5.0)

    with pytest.raises(AIProviderUnavailableError):
        await provider.generate("teste")


@pytest.mark.asyncio
@pytest.mark.parametrize("empty_text", [None, "", "   \n  "])
async def test_gemini_provider_resposta_vazia_lanca_invalid_response(empty_text):
    async def empty_handler(**kwargs):
        return SimpleNamespace(text=empty_text)

    client, _ = _make_fake_client(empty_handler)
    provider = GeminiAIProvider(client=client, timeout=5.0)

    with pytest.raises(AIInvalidResponseError, match="vazia"):
        await provider.generate("teste")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw_response",
    [
        "isto nao e json",
        '{"type": "desconhecido", "message": "oi", "command": null}',
    ],
)
async def test_ai_service_converte_json_ou_schema_invalido_em_ai_invalid_response(raw_response):
    service = AIService(
        provider=_StubProvider(raw_response),
        paser=IAResponseParser(),
        prompt_builder=_StaticPromptBuilder("Instruções completas"),
    )

    with pytest.raises(AIInvalidResponseError):
        await service.generate("oi")


@pytest.mark.parametrize(
    ("exc", "expected_status"),
    [
        (AITimeoutError("timeout"), 504),
        (AIRateLimitError("cota"), 429),
        (AIInvalidResponseError("json ruim"), 502),
        (AIProviderUnavailableError("indisponivel"), 503),
        (AIConfigurationError("sem chave"), 503),
        (AIAuthenticationError("chave invalida"), 503),
    ],
)
def test_command_routes_mapeia_erros_ia_para_http(monkeypatch, exc, expected_status):
    test_app = FastAPI()
    test_app.include_router(command_routes.router)
    test_app.dependency_overrides[get_db] = lambda: None
    test_app.dependency_overrides[get_current_user_id] = lambda: 1

    class _FailingAIService:
        async def generate(self, prompt: str):
            raise exc

    monkeypatch.setattr(command_routes.interpreter, "interpret", lambda text: None)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: _FailingAIService())

    with TestClient(test_app) as client:
        response = client.post("/commands/", json={"text": "Olá Atlas"})

    assert response.status_code == expected_status
    assert response.json()["detail"] == str(exc)


@pytest.mark.asyncio
@pytest.mark.parametrize("failure_mode", ["503", "429", "timeout"])
async def test_gemini_provider_usa_fallback_quando_modelo_principal_falha(failure_mode):
    called_models = []

    async def handler(**kwargs):
        model_name = kwargs["model"]
        called_models.append(model_name)
        if model_name == "gemini-principal":
            if failure_mode == "503":
                raise genai_errors.APIError(503, {"error": {"message": "indisponivel"}})
            if failure_mode == "429":
                raise genai_errors.APIError(429, {"error": {"message": "cota"}})
            await asyncio.sleep(0.2)
        return SimpleNamespace(text='{"type": "conversation", "message": "Ok via fallback", "command": null}')

    client, _ = _make_fake_client(handler)
    provider = GeminiAIProvider(
        client=client,
        model="gemini-principal",
        fallback_models=["gemini-fallback"],
        timeout=0.05,
    )

    resposta = await provider.generate("teste")
    assert "Ok via fallback" in resposta
    assert called_models == ["gemini-principal", "gemini-fallback"]


@pytest.mark.asyncio
async def test_gemini_provider_nao_usa_fallback_em_erro_de_autenticacao():
    called_models = []

    async def handler(**kwargs):
        called_models.append(kwargs["model"])
        raise genai_errors.APIError(401, {"error": {"message": "chave invalida"}})

    client, _ = _make_fake_client(handler)
    provider = GeminiAIProvider(
        client=client,
        model="gemini-principal",
        fallback_models=["gemini-fallback"],
        timeout=5.0,
    )

    with pytest.raises(AIAuthenticationError):
        await provider.generate("teste")

    assert called_models == ["gemini-principal"]


@pytest.mark.asyncio
async def test_gemini_provider_propaga_erro_quando_principal_e_fallback_falham():
    called_models = []

    async def handler(**kwargs):
        called_models.append(kwargs["model"])
        raise genai_errors.APIError(503, {"error": {"message": "fora do ar"}})

    client, _ = _make_fake_client(handler)
    provider = GeminiAIProvider(
        client=client,
        model="gemini-principal",
        fallback_models=["gemini-fallback"],
        timeout=5.0,
    )

    with pytest.raises(AIProviderUnavailableError):
        await provider.generate("teste")

    assert called_models == ["gemini-principal", "gemini-fallback"]
