import asyncio
import json
import os
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.prompt_builder import PromptBuilder
from backend.app.ai.providers.base import BaseAIProvider
from backend.app.ai.providers.gemini import GeminiAIProvider
from backend.app.ai.providers.parser import IAResponseParser
from backend.app.database.base import Base
from backend.app.database.connection import get_db
from backend.app.models.reminder import Reminder  # noqa: F401
from backend.app.models.user import User  # noqa: F401
from backend.app.routes import command_routes
from backend.app.routes.auth_routes import router as auth_router
from backend.app.routes.user_routes import router as user_router
from backend.app.services.ai_service import AIService

FIXED_NOW = datetime(2026, 12, 3, 20, 0, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))


class RecordingStubProvider(BaseAIProvider):
    """Provedor simulado que registra prompts reais montados pelo AIService."""

    def __init__(self, responses: list[str] | str):
        self._responses = [responses] if isinstance(responses, str) else list(responses)
        self.prompts: list[str] = []
        self.last_prompt: str | None = None

    async def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        self.last_prompt = prompt
        if len(self._responses) > 1:
            return self._responses.pop(0)
        return self._responses[0]


class FakeMusicService:
    """Serviço de música simulado sem acesso externo à API do YouTube."""

    def __init__(self, video_id: str = "abc123xyz"):
        self.video_id = video_id
        self.calls: list[tuple[str | None, str | None]] = []

    def tocar_musica_service(self, musica: str | None, cantor: str | None):
        self.calls.append((musica, cantor))
        return {"video_id": self.video_id}


class _FakeModels:
    def __init__(self, handler):
        self._handler = handler
        self.last_call = None

    async def generate_content(self, **kwargs):
        self.last_call = kwargs
        return await self._handler(**kwargs)


def _make_fake_gemini_client(handler):
    models = _FakeModels(handler)
    return SimpleNamespace(aio=SimpleNamespace(models=models)), models


def _build_real_ai_service(provider: BaseAIProvider, prompt_builder: PromptBuilder | None = None) -> AIService:
    return AIService(
        provider=provider,
        paser=IAResponseParser(),
        prompt_builder=prompt_builder or PromptBuilder("AGENT.md", "CONTRATO_IA.md"),
        timezone_name="America/Sao_Paulo",
        clock=lambda: FIXED_NOW,
    )


def _install_pipeline_spies(monkeypatch: pytest.MonkeyPatch):
    """Espiona CommandValidator e Dispatcher para garantir ordem e ausência de bypass."""
    state = {
        "validator_calls": 0,
        "dispatcher_calls": 0,
        "call_order": [],
        "dispatched_commands": [],
    }
    orig_validate = command_routes.validator.validate
    orig_dispatch = command_routes.dispatcher.dispatch

    def spy_validate(command):
        state["validator_calls"] += 1
        state["call_order"].append("validator")
        return orig_validate(command)

    def spy_dispatch(*args, **kwargs):
        state["dispatcher_calls"] += 1
        state["call_order"].append("dispatcher")
        state["dispatched_commands"].append(kwargs.get("command"))
        return orig_dispatch(*args, **kwargs)

    monkeypatch.setattr(command_routes.validator, "validate", spy_validate)
    monkeypatch.setattr(command_routes.dispatcher, "dispatch", spy_dispatch)
    return state


@pytest.fixture()
def client():
    """App FastAPI local com SQLite em memória (StaticPool), isolado do PostgreSQL real."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    test_app = FastAPI()
    test_app.include_router(user_router)
    test_app.include_router(auth_router)
    test_app.include_router(command_routes.router)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    test_app.dependency_overrides[get_db] = override_get_db

    with TestClient(test_app) as test_client:
        yield test_client

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def _create_user_and_login(
    client: TestClient,
    name: str,
    email: str,
    password: str = "SenhaForte!123",
) -> tuple[dict, str]:
    create_resp = client.post(
        "/users/",
        json={"name": name, "email": email, "password": password},
    )
    assert create_resp.status_code == 201

    login_resp = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200
    return create_resp.json(), login_resp.json()["access_token"]


# 1 e 2. Conversas comuns e perguntas/respostas via AIService real
@pytest.mark.parametrize(
    ("mensagem_usuario", "resposta_ia"),
    [
        ("Bom dia, Atlas!", "Bom dia! Como posso ajudar?"),
        ("O que é FastAPI?", "FastAPI é um framework web moderno em Python."),
    ],
)
def test_brain_conversas_e_perguntas_nao_acionam_dispatcher(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    mensagem_usuario: str,
    resposta_ia: str,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    spies = _install_pipeline_spies(monkeypatch)

    provider = RecordingStubProvider(
        json.dumps(
            {
                "type": "conversation",
                "message": resposta_ia,
                "command": None,
            }
        )
    )
    ai_service = _build_real_ai_service(provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    resp = client.post("/commands/", headers=headers, json={"text": mensagem_usuario})

    assert resp.status_code == 200
    resp_body = resp.json()
    assert isinstance(resp_body["conversation_id"], str) and resp_body["conversation_id"]
    assert resp_body == {
        "tipo": "conversa",
        "acao": None,
        "mensagem": resposta_ia,
        "dados": None,
        "musica_id": None,
        "conversation_id": resp_body["conversation_id"],
    }
    assert spies["validator_calls"] == 0
    assert spies["dispatcher_calls"] == 0
    assert provider.last_prompt is not None
    assert "# Documento: AGENT.md" in provider.last_prompt
    assert "# Documento: CONTRATO_IA.md" in provider.last_prompt
    assert "Contexto temporal atual:" in provider.last_prompt
    assert mensagem_usuario in provider.last_prompt


# 3 e 11. Comandos de lembrete via AIService real (criar, listar, atualizar, deletar)
def test_brain_lembretes_completos_via_ai_service_real(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    user, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    spies = _install_pipeline_spies(monkeypatch)
    builder = PromptBuilder("AGENT.md", "CONTRATO_IA.md")

    # Etapa 1: criar
    provider_criar = RecordingStubProvider(
        json.dumps(
            {
                "type": "action",
                "message": "Vou criar seu lembrete.",
                "command": {
                    "type": "lembrete",
                    "action": "criar",
                    "data": {
                        "title": "Revisar PR",
                        "description": "Conferir testes",
                        "remind_at": "2026-12-03T21:00:00",
                    },
                },
            }
        )
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: _build_real_ai_service(provider_criar, builder),
    )

    resp_create = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Preciso lembrar de revisar o PR hoje às 21h"},
    )
    assert resp_create.status_code == 200
    body_create = resp_create.json()
    assert body_create["tipo"] == "lembrete"
    assert body_create["acao"] == "criar"
    assert body_create["musica_id"] is None
    reminder_id = body_create["dados"]["id"]
    assert body_create["dados"]["user_id"] == user["id"]
    assert body_create["dados"]["title"] == "Revisar PR"
    assert body_create["dados"]["description"] == "Conferir testes"
    assert spies["call_order"] == ["validator", "dispatcher"]

    # Etapa 2: listar
    provider_listar = RecordingStubProvider(
        json.dumps(
            {
                "type": "action",
                "message": "Listando seus lembretes.",
                "command": {"type": "lembrete", "action": "listar", "data": None},
            }
        )
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: _build_real_ai_service(provider_listar, builder),
    )

    resp_list = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Quais são os meus lembretes?"},
    )
    assert resp_list.status_code == 200
    body_list = resp_list.json()
    assert body_list["tipo"] == "lembrete"
    assert body_list["acao"] == "listar"
    assert body_list["mensagem"] == "1 lembrete(s) encontrado(s)."
    assert len(body_list["dados"]) == 1
    assert body_list["dados"][0]["id"] == reminder_id

    # Etapa 3: atualizar
    provider_atualizar = RecordingStubProvider(
        json.dumps(
            {
                "type": "action",
                "message": "Atualizando lembrete.",
                "command": {
                    "type": "lembrete",
                    "action": "atualizar",
                    "data": {
                        "reminder_id": reminder_id,
                        "title": "Revisar PR do Atlas",
                        "description": "Conferir testes e contratos",
                        "remind_at": "2026-12-04T10:00:00",
                        "completed": True,
                    },
                },
            }
        )
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: _build_real_ai_service(provider_atualizar, builder),
    )

    resp_update = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Muda meu lembrete para Revisar PR do Atlas amanhã às 10h e conclui"},
    )
    assert resp_update.status_code == 200
    body_update = resp_update.json()
    assert body_update["tipo"] == "lembrete"
    assert body_update["acao"] == "atualizar"
    assert body_update["dados"]["title"] == "Revisar PR do Atlas"
    assert body_update["dados"]["completed"] is True

    # Etapa 4: deletar
    provider_deletar = RecordingStubProvider(
        json.dumps(
            {
                "type": "action",
                "message": "Removendo lembrete.",
                "command": {
                    "type": "lembrete",
                    "action": "deletar",
                    "data": {"reminder_id": reminder_id},
                },
            }
        )
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: _build_real_ai_service(provider_deletar, builder),
    )

    resp_delete = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Pode apagar esse lembrete"},
    )
    assert resp_delete.status_code == 200
    delete_body = resp_delete.json()
    assert isinstance(delete_body["conversation_id"], str) and delete_body["conversation_id"]
    assert delete_body == {
        "tipo": "lembrete",
        "acao": "deletar",
        "mensagem": "Lembrete removido com sucesso.",
        "dados": {"reminder_id": reminder_id},
        "musica_id": None,
        "conversation_id": delete_body["conversation_id"],
    }
    assert spies["validator_calls"] == 4
    assert spies["dispatcher_calls"] == 4
    assert spies["call_order"] == [
        "validator",
        "dispatcher",
        "validator",
        "dispatcher",
        "validator",
        "dispatcher",
        "validator",
        "dispatcher",
    ]


# 4. Comandos de música via AIService real (música+artista e somente artista)
def test_brain_musica_via_ai_service_real_com_artista_e_somente_artista(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    spies = _install_pipeline_spies(monkeypatch)

    fake_music = FakeMusicService(video_id="yt_vid_999")
    monkeypatch.setattr(command_routes.dispatcher, "music_service", fake_music)

    provider = RecordingStubProvider(
        [
            json.dumps(
                {
                    "type": "action",
                    "message": "Vou tocar Tempo Perdido.",
                    "command": {
                        "type": "musica",
                        "action": "tocar",
                        "data": {"musica": "Tempo Perdido", "artist": "Legião Urbana"},
                    },
                }
            ),
            json.dumps(
                {
                    "type": "action",
                    "message": "Vou tocar Legião Urbana.",
                    "command": {
                        "type": "musica",
                        "action": "tocar",
                        "data": {"musica": None, "artist": "Legião Urbana"},
                    },
                }
            ),
        ]
    )
    ai_service = _build_real_ai_service(provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    resp1 = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Coloca Tempo Perdido do Legião Urbana"},
    )
    assert resp1.status_code == 200
    body1 = resp1.json()
    assert isinstance(body1["conversation_id"], str) and body1["conversation_id"]
    assert body1 == {
        "tipo": "musica",
        "acao": "tocar",
        "mensagem": "Tocando Tempo Perdido.",
        "dados": {"video_id": "yt_vid_999"},
        "musica_id": {"video_id": "yt_vid_999"},
        "conversation_id": body1["conversation_id"],
    }
    assert "None!" not in body1["mensagem"]

    resp2 = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Quero ouvir algo de Legião Urbana"},
    )
    assert resp2.status_code == 200
    body2 = resp2.json()
    assert isinstance(body2["conversation_id"], str) and body2["conversation_id"]
    assert body2 == {
        "tipo": "musica",
        "acao": "tocar",
        "mensagem": "Tocando Legião Urbana.",
        "dados": {"video_id": "yt_vid_999"},
        "musica_id": {"video_id": "yt_vid_999"},
        "conversation_id": body2["conversation_id"],
    }
    assert "None!" not in body2["mensagem"]
    assert fake_music.calls == [
        ("Tempo Perdido", "Legião Urbana"),
        (None, "Legião Urbana"),
    ]
    assert spies["call_order"] == ["validator", "dispatcher", "validator", "dispatcher"]


# 5 e 6. Informações incompletas e ambiguidades de horário -> clarification sem Dispatcher
@pytest.mark.parametrize(
    ("mensagem_usuario", "pergunta_ia"),
    [
        ("Me lembra de estudar Python", "Qual dia e horário você deseja estudar Python?"),
        ("Me lembra de estudar às 18h", "Em qual dia você deseja o lembrete às 18:00?"),
        ("Coloca uma música aí", "Qual música ou artista você quer ouvir?"),
        ("Me lembra de estudar amanhã às 8", "Você prefere 08:00 ou 20:00?"),
    ],
)
def test_brain_incompletos_e_ambiguidades_retornam_clarification_sem_dispatcher(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    mensagem_usuario: str,
    pergunta_ia: str,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    spies = _install_pipeline_spies(monkeypatch)

    provider = RecordingStubProvider(
        json.dumps(
            {
                "type": "clarification",
                "message": pergunta_ia,
                "command": None,
            }
        )
    )
    ai_service = _build_real_ai_service(provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    resp = client.post("/commands/", headers=headers, json={"text": mensagem_usuario})

    assert resp.status_code == 200
    clarif_body = resp.json()
    assert isinstance(clarif_body["conversation_id"], str) and clarif_body["conversation_id"]
    assert clarif_body == {
        "tipo": "clarification",
        "acao": None,
        "mensagem": pergunta_ia,
        "dados": None,
        "musica_id": None,
        "conversation_id": clarif_body["conversation_id"],
    }
    assert spies["validator_calls"] == 0
    assert spies["dispatcher_calls"] == 0


# 7. Datas relativas com clock fixo em America/Sao_Paulo e persistência no SQLite
def test_brain_datas_relativas_e_contexto_temporal_no_prompt_e_sqlite(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    spies = _install_pipeline_spies(monkeypatch)

    casos = [
        ("Me lembra de tomar remédio hoje às 22h", "Tomar remédio", "2026-12-03T22:00:00"),
        ("Me lembra de correr amanhã às 20h", "Correr", "2026-12-04T20:00:00"),
        (
            "Me lembra de consultar médico depois de amanhã às 09:30",
            "Consultar médico",
            "2026-12-05T09:30:00",
        ),
    ]
    provider = RecordingStubProvider(
        [
            json.dumps(
                {
                    "type": "action",
                    "message": f"Criando {titulo}.",
                    "command": {
                        "type": "lembrete",
                        "action": "criar",
                        "data": {"title": titulo, "remind_at": remind_at},
                    },
                }
            )
            for _, titulo, remind_at in casos
        ]
    )
    ai_service = _build_real_ai_service(provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    for texto_usuario, titulo_esperado, remind_at_esperado in casos:
        resp = client.post("/commands/", headers=headers, json={"text": texto_usuario})
        assert resp.status_code == 200
        body = resp.json()
        assert body["tipo"] == "lembrete"
        assert body["acao"] == "criar"
        assert body["dados"]["title"] == titulo_esperado
        assert body["dados"]["remind_at"] == remind_at_esperado

    assert len(provider.prompts) == 3
    for prompt_recebido in provider.prompts:
        assert "AGENT.md" in prompt_recebido
        assert "CONTRATO_IA.md" in prompt_recebido
        assert "Contexto temporal atual:" in prompt_recebido
        assert "2026-12-03" in prompt_recebido
        assert "America/Sao_Paulo" in prompt_recebido

    list_resp = client.post("/commands/", headers=headers, json={"text": "listar lembretes"})
    assert list_resp.status_code == 200
    salvos = list_resp.json()["dados"]
    assert [(item["title"], item["remind_at"]) for item in salvos] == [
        (titulo, remind_at) for _, titulo, remind_at in casos
    ]
    assert spies["validator_calls"] == 4
    assert spies["dispatcher_calls"] == 4


# 8. JSON inválido passando por AIService + IAResponseParser reais -> 502 e dispatcher_calls == 0
@pytest.mark.parametrize(
    "raw_response",
    [
        "olá sem json",
        '{"type": "conversation"',
        '```json\n{"type": "conversation", "message": "Oi", "command": null}\n```',
        '{"type": "invalido", "message": "Oi", "command": null}',
        '{"type": "action", "message": "Vou fazer", "command": null}',
    ],
)
def test_brain_json_invalido_retorna_502_sem_acionar_dispatcher(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    raw_response: str,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    spies = _install_pipeline_spies(monkeypatch)

    provider = RecordingStubProvider(raw_response)
    ai_service = _build_real_ai_service(provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    resp = client.post("/commands/", headers=headers, json={"text": "Converse comigo"})

    assert resp.status_code == 502
    assert spies["validator_calls"] == 0
    assert spies["dispatcher_calls"] == 0


# 9. Indisponibilidade da Gemini passando pelo GeminiAIProvider REAL (client mockado) + AIService REAL
@pytest.mark.parametrize(
    ("scenario", "expected_status"),
    [
        ("timeout", 504),
        ("rate_limit_429", 429),
        ("unavailable_503", 503),
        ("unavailable_500", 503),
        ("auth_401", 503),
        ("connection_error", 503),
        ("empty_response", 502),
    ],
)
def test_brain_indisponibilidade_gemini_real_mapeia_http_sem_dispatcher(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    scenario: str,
    expected_status: int,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    spies = _install_pipeline_spies(monkeypatch)

    async def handler(**kwargs):
        if scenario == "timeout":
            await asyncio.sleep(0.2)
            return SimpleNamespace(text="{}")
        if scenario == "rate_limit_429":
            raise genai_errors.APIError(429, {"error": {"message": "quota"}})
        if scenario == "unavailable_503":
            raise genai_errors.APIError(503, {"error": {"message": "unavailable"}})
        if scenario == "unavailable_500":
            raise genai_errors.APIError(500, {"error": {"message": "internal"}})
        if scenario == "auth_401":
            raise genai_errors.APIError(401, {"error": {"message": "unauthorized"}})
        if scenario == "connection_error":
            raise ConnectionError("sem conexão")
        if scenario == "empty_response":
            return SimpleNamespace(text="   \n  ")
        raise AssertionError(f"Cenário desconhecido: {scenario}")

    fake_client, _ = _make_fake_gemini_client(handler)
    gemini_provider = GeminiAIProvider(
        client=fake_client,
        model="gemini-test",
        timeout=0.02 if scenario == "timeout" else 5.0,
    )
    ai_service = _build_real_ai_service(gemini_provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    resp = client.post("/commands/", headers=headers, json={"text": "Olá Atlas"})

    assert resp.status_code == expected_status
    assert spies["validator_calls"] == 0
    assert spies["dispatcher_calls"] == 0


# 10a. Comandos não implementados: IA responde conversation/clarification sem chamar Dispatcher
@pytest.mark.parametrize("resp_type", ["conversation", "clarification"])
def test_brain_comando_nao_implementado_tratado_como_conversa_ou_clarification(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    resp_type: str,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    spies = _install_pipeline_spies(monkeypatch)

    provider = RecordingStubProvider(
        json.dumps(
            {
                "type": resp_type,
                "message": "Ainda não suporto alarmes, mas posso criar um lembrete para amanhã às 07:00.",
                "command": None,
            }
        )
    )
    ai_service = _build_real_ai_service(provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    resp = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Cria um alarme para amanhã às 7h"},
    )

    assert resp.status_code == 200
    assert resp.json()["tipo"] == ("conversa" if resp_type == "conversation" else "clarification")
    assert spies["validator_calls"] == 0
    assert spies["dispatcher_calls"] == 0


# 10b e 11. IA tentando inventar ações fora do contrato -> 400 no CommandValidator e Dispatcher nunca chamado
@pytest.mark.parametrize(
    ("cmd_type", "cmd_action", "cmd_data"),
    [
        ("alarme", "criar", {"title": "Acordar"}),
        ("whatsapp", "enviar", {"title": "Oi"}),
        ("musica", "buscar", {"musica": "Evidências"}),
        ("musica", "parar", {"musica": "Evidências"}),
    ],
)
def test_brain_acoes_fora_do_contrato_barradas_no_validator_sem_dispatcher(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    cmd_type: str,
    cmd_action: str,
    cmd_data: dict,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    spies = _install_pipeline_spies(monkeypatch)

    provider = RecordingStubProvider(
        json.dumps(
            {
                "type": "action",
                "message": "Executando operação.",
                "command": {
                    "type": cmd_type,
                    "action": cmd_action,
                    "data": cmd_data,
                },
            }
        )
    )
    ai_service = _build_real_ai_service(provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    resp = client.post("/commands/", headers=headers, json={"text": "Execute algo não suportado"})

    assert resp.status_code == 400
    assert "Operação não possui schema de validação" in resp.json()["detail"]
    assert spies["validator_calls"] == 1
    assert spies["call_order"] == ["validator"]
    assert spies["dispatcher_calls"] == 0


# 12. Fluxo completo do backend: cadastro + login JWT + alternância Interpreter/AIService + ownership
def test_brain_fluxo_completo_alternando_interpreter_e_ai_service_com_ownership(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token_a = _create_user_and_login(client, "Alice", "alice@example.com")
    _, token_b = _create_user_and_login(client, "Bob", "bob@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    spies = _install_pipeline_spies(monkeypatch)
    builder = PromptBuilder("AGENT.md", "CONTRATO_IA.md")

    ai_calls = 0

    class CountingProvider(RecordingStubProvider):
        async def generate(self, prompt: str) -> str:
            nonlocal ai_calls
            ai_calls += 1
            return await super().generate(prompt)

    # 1. Bob cria um lembrete via Interpreter local (IA NÃO deve ser chamada)
    provider_sentinel = CountingProvider(
        json.dumps({"type": "conversation", "message": "não deveria rodar", "command": None})
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: _build_real_ai_service(provider_sentinel, builder),
    )

    resp_bob_create = client.post(
        "/commands/",
        headers=headers_b,
        json={"text": "criar lembrete reunião do Bob amanhã às 11:00"},
    )
    assert resp_bob_create.status_code == 200
    bob_id = resp_bob_create.json()["dados"]["id"]
    assert ai_calls == 0

    # 2. Alice conversa em linguagem natural -> aciona AIService real (sem Dispatcher)
    provider_conv = CountingProvider(
        json.dumps({"type": "conversation", "message": "Olá Alice!", "command": None})
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: _build_real_ai_service(provider_conv, builder),
    )
    resp_alice_conv = client.post("/commands/", headers=headers_a, json={"text": "Oi Atlas, tudo bem?"})
    assert resp_alice_conv.status_code == 200
    assert resp_alice_conv.json()["tipo"] == "conversa"
    assert ai_calls == 1

    # 3. Alice cria lembrete via AIService real (linguagem natural)
    provider_create_a = CountingProvider(
        json.dumps(
            {
                "type": "action",
                "message": "Criando lembrete da Alice.",
                "command": {
                    "type": "lembrete",
                    "action": "criar",
                    "data": {"title": "Estudar SQLite", "remind_at": "2026-12-04T15:00:00"},
                },
            }
        )
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: _build_real_ai_service(provider_create_a, builder),
    )
    resp_alice_create = client.post(
        "/commands/",
        headers=headers_a,
        json={"text": "Me lembra de estudar SQLite amanhã às 15h"},
    )
    assert resp_alice_create.status_code == 200
    alice_id = resp_alice_create.json()["dados"]["id"]
    assert ai_calls == 2

    # 4. Alice lista via Interpreter local -> vê só o próprio lembrete, sem chamar IA
    resp_alice_list = client.post("/commands/", headers=headers_a, json={"text": "listar lembretes"})
    assert resp_alice_list.status_code == 200
    lista_alice = resp_alice_list.json()["dados"]
    assert [item["id"] for item in lista_alice] == [alice_id]
    assert ai_calls == 2

    # 5. Alice tenta deletar/atualizar o lembrete do Bob via AIService real -> 404 (ownership)
    provider_attack = CountingProvider(
        [
            json.dumps(
                {
                    "type": "action",
                    "message": "Deletando.",
                    "command": {
                        "type": "lembrete",
                        "action": "deletar",
                        "data": {"reminder_id": bob_id},
                    },
                }
            ),
            json.dumps(
                {
                    "type": "action",
                    "message": "Atualizando.",
                    "command": {
                        "type": "lembrete",
                        "action": "atualizar",
                        "data": {
                            "reminder_id": bob_id,
                            "title": "Invadido",
                            "remind_at": "2026-12-04T12:00:00",
                            "completed": True,
                        },
                    },
                }
            ),
        ]
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: _build_real_ai_service(provider_attack, builder),
    )

    del_other = client.post("/commands/", headers=headers_a, json={"text": "apague aquele outro registro"})
    upd_other = client.post("/commands/", headers=headers_a, json={"text": "altere aquele outro registro"})
    assert del_other.status_code == 404
    assert upd_other.status_code == 404
    assert ai_calls == 4

    # 6. Bob confirma via Interpreter local que seu lembrete está intacto (sem chamar IA)
    resp_bob_list = client.post("/commands/", headers=headers_b, json={"text": "listar lembretes"})
    assert resp_bob_list.status_code == 200
    assert len(resp_bob_list.json()["dados"]) == 1
    assert resp_bob_list.json()["dados"][0]["id"] == bob_id
    assert resp_bob_list.json()["dados"][0]["title"] == "reuniao do bob"
    assert ai_calls == 4
    assert spies["validator_calls"] == spies["dispatcher_calls"] == 6
