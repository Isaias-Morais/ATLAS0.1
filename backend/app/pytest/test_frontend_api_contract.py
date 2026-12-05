import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")

import pytest
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.exceptions import AIProviderUnavailableError
from backend.app.ai.prompt_builder import PromptBuilder
from backend.app.ai.providers.base import BaseAIProvider
from backend.app.ai.providers.parser import IAResponseParser
from backend.app.config.config import CORS_ALLOW_ORIGINS
from backend.app.database.base import Base
from backend.app.database.connection import get_db
from backend.app.main import mount_frontend
from backend.app.models.conversation import Conversation, ConversationMessage  # noqa: F401
from backend.app.models.memory import UserMemory  # noqa: F401
from backend.app.models.reminder import Reminder  # noqa: F401
from backend.app.models.user import User  # noqa: F401
from backend.app.routes import command_routes
from backend.app.routes.auth_routes import router as auth_router
from backend.app.routes.conversation_routes import router as conversation_router
from backend.app.routes.memory_routes import router as memory_router
from backend.app.routes.reminder_routes import router as reminder_router
from backend.app.routes.user_routes import router as user_router
from backend.app.services.ai_service import AIService

FIXED_NOW = datetime(2026, 12, 3, 20, 0, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))


class RecordingStubProvider(BaseAIProvider):
    def __init__(self, responses: list[str] | str):
        self._responses = [responses] if isinstance(responses, str) else list(responses)
        self.prompts: list[str] = []

    async def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if len(self._responses) > 1:
            return self._responses.pop(0)
        return self._responses[0]


class FakeMusicService:
    def tocar_musica_service(self, musica: str | None, cantor: str | None):
        return {"video_id": "front_vid_001"}


def _build_real_ai_service(provider: BaseAIProvider) -> AIService:
    return AIService(
        provider=provider,
        paser=IAResponseParser(),
        prompt_builder=PromptBuilder("AGENT.md", "CONTRATO_IA.md"),
        timezone_name="America/Sao_Paulo",
        clock=lambda: FIXED_NOW,
    )


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch):
    """App FastAPI isolado espelhando CORS e rotas consumidas pelo frontend em SQLite em memória."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    test_app = FastAPI()
    test_app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ALLOW_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    test_app.include_router(user_router)
    test_app.include_router(auth_router)
    test_app.include_router(command_routes.router)
    test_app.include_router(conversation_router)
    test_app.include_router(memory_router)
    test_app.include_router(reminder_router)
    mount_frontend(test_app)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    test_app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(command_routes.dispatcher, "music_service", FakeMusicService())

    with TestClient(test_app) as test_client:
        yield test_client

    test_app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_cors_allow_origins_padrao_e_preflight_options(client: TestClient):
    for origin_esperada in (
        "http://localhost:63343",
        "http://localhost:63344",
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    ):
        assert origin_esperada in CORS_ALLOW_ORIGINS

    preflight_ok = client.options(
        "/commands/",
        headers={
            "Origin": "http://127.0.0.1:5500",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert preflight_ok.status_code == 200
    assert preflight_ok.headers.get("access-control-allow-origin") == "http://127.0.0.1:5500"
    assert preflight_ok.headers.get("access-control-allow-credentials") == "true"

    preflight_blocked = client.options(
        "/commands/",
        headers={
            "Origin": "https://nao-autorizado.example.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert preflight_blocked.status_code == 400
    assert "access-control-allow-origin" not in preflight_blocked.headers


def test_contrato_completo_fluxo_frontend_auth_commands_lembretes_historico_e_erros(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    # 1. Cadastro e login conforme auth.js / login.js
    create_resp = client.post(
        "/users/",
        json={"name": "Frontend User", "email": "front@example.com", "password": "SenhaForte!123"},
    )
    assert create_resp.status_code == 201
    user_id = create_resp.json()["id"]

    login_resp = client.post(
        "/auth/login",
        json={"email": "front@example.com", "password": "SenhaForte!123"},
    )
    assert login_resp.status_code == 200
    login_data = login_resp.json()
    assert login_data["token_type"] == "bearer"
    token = login_data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Validação de sessão em GET /auth/me (auth.js)
    me_ok = client.get("/auth/me", headers=headers)
    assert me_ok.status_code == 200
    assert me_ok.json() == {"user_id": user_id}

    me_no_token = client.get("/auth/me")
    assert me_no_token.status_code in (401, 403)

    me_bad_token = client.get("/auth/me", headers={"Authorization": "Bearer token-invalido"})
    assert me_bad_token.status_code == 401

    # 3. Fluxo multi-turno em POST /commands/ com AIService real
    provider = RecordingStubProvider(
        [
            json.dumps(
                {
                    "type": "clarification",
                    "message": "Você gostaria de estudar inglês amanhã às 08:00 ou às 20:00?",
                    "command": None,
                }
            ),
            json.dumps(
                {
                    "type": "action",
                    "message": "Lembrete criado.",
                    "command": {
                        "type": "lembrete",
                        "action": "criar",
                        "data": {
                            "title": "Estudar inglês",
                            "remind_at": "2026-12-04T20:00:00",
                        },
                    },
                }
            ),
        ]
    )
    ai_service = _build_real_ai_service(provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    turno1 = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Me lembra de estudar inglês amanhã às 8"},
    )
    assert turno1.status_code == 200
    body_t1 = turno1.json()
    assert body_t1["tipo"] == "clarification"
    assert body_t1["acao"] is None
    assert body_t1["dados"] is None
    assert body_t1["musica_id"] is None
    conv_id = body_t1["conversation_id"]
    assert isinstance(conv_id, str) and len(conv_id) == 36

    turno2 = client.post(
        "/commands/",
        headers=headers,
        json={"text": "às 20 horas", "conversation_id": conv_id},
    )
    assert turno2.status_code == 200
    body_t2 = turno2.json()
    assert body_t2["tipo"] == "lembrete"
    assert body_t2["acao"] == "criar"
    assert body_t2["conversation_id"] == conv_id
    assert body_t2["musica_id"] is None
    assert body_t2["dados"]["title"] == "Estudar inglês"
    assert body_t2["dados"]["remind_at"] == "2026-12-04T20:00:00"

    # 4. GET /reminders/get_all no contrato consumido por buscarLembretes()
    rem_resp = client.get("/reminders/get_all", headers=headers)
    assert rem_resp.status_code == 200
    reminders = rem_resp.json()
    assert len(reminders) == 1
    assert set(("id", "title", "description", "remind_at", "completed")).issubset(
        reminders[0].keys()
    )
    assert reminders[0]["title"] == "Estudar inglês"
    assert reminders[0]["remind_at"] == "2026-12-04T20:00:00"
    assert reminders[0]["completed"] is False

    # 5. GET /conversations/{id}/messages em ordem cronológica (buscarMensagensConversa)
    hist_resp = client.get(f"/conversations/{conv_id}/messages", headers=headers)
    assert hist_resp.status_code == 200
    messages = hist_resp.json()
    assert len(messages) == 4
    assert [m["role"] for m in messages] == ["user", "assistant", "user", "assistant"]
    assert [m["response_type"] for m in messages] == [None, "clarification", None, "lembrete"]
    assert messages[0]["content"] == "Me lembra de estudar inglês amanhã às 8"
    assert messages[2]["content"] == "às 20 horas"
    for msg in messages:
        assert set(("id", "role", "content", "response_type", "action_name", "created_at")).issubset(
            msg.keys()
        )

    # 6. Entrada vazia -> 400 com detail legível; erro simulado de IA -> 503 com detail legível
    empty_resp = client.post("/commands/", headers=headers, json={"text": ""})
    assert empty_resp.status_code == 400
    assert empty_resp.json()["detail"] == "O comando não pode estar vazio."

    class _UnavailableAIService:
        async def generate(self, prompt: str, history=None, memories=None):
            raise AIProviderUnavailableError("Provedor de IA temporariamente indisponível.")

    monkeypatch.setattr(command_routes, "get_ai_service", lambda: _UnavailableAIService())
    err_resp = client.post("/commands/", headers=headers, json={"text": "Olá Atlas"})
    assert err_resp.status_code == 503
    assert err_resp.json()["detail"] == "Provedor de IA temporariamente indisponível."


def test_mount_frontend_em_app_serve_paginas_e_deteccao_same_origin(client: TestClient):
    redirect_resp = client.get("/app", follow_redirects=False)
    assert redirect_resp.status_code == 307
    assert redirect_resp.headers.get("location") == "/app/"

    index_resp = client.get("/app/")
    assert index_resp.status_code == 200
    assert "Atlas" in index_resp.text
    assert 'id="chat-form"' in index_resp.text

    login_resp = client.get("/app/login.html")
    assert login_resp.status_code == 200

    register_resp = client.get("/app/register.html")
    assert register_resp.status_code == 200

    auth_js_resp = client.get("/app/js/auth.js")
    assert auth_js_resp.status_code == 200
    assert "resolverApiBaseUrl" in auth_js_resp.text
    assert '"/app/"' in auth_js_resp.text
