import json
import os
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.ai.prompt_builder import PromptBuilder
from backend.app.ai.providers.base import BaseAIProvider
from backend.app.ai.providers.parser import IAResponseParser
from backend.app.database.base import Base
from backend.app.database.connection import get_db
from backend.app.models.conversation import Conversation, ConversationMessage  # noqa: F401
from backend.app.models.memory import UserMemory  # noqa: F401
from backend.app.models.reminder import Reminder  # noqa: F401
from backend.app.models.user import User  # noqa: F401
from backend.app.routes import command_routes
from backend.app.routes.auth_routes import router as auth_router
from backend.app.routes.conversation_routes import router as conversation_router
from backend.app.routes.memory_routes import router as memory_router
from backend.app.routes.user_routes import router as user_router
from backend.app.services import conversation_service
from backend.app.services.ai_service import AIService

FIXED_NOW = datetime(2026, 12, 3, 20, 0, 0, tzinfo=ZoneInfo("America/Sao_Paulo"))


class RecordingStubProvider(BaseAIProvider):
    """Provedor simulado que registra cada prompt completo gerado pelo AIService."""

    def __init__(self, responses: list[str] | str):
        self._responses = [responses] if isinstance(responses, str) else list(responses)
        self.prompts: list[str] = []

    async def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if len(self._responses) > 1:
            return self._responses.pop(0)
        return self._responses[0]


class FakeMusicService:
    """Serviço de música simulado sem acesso externo ao YouTube."""

    def __init__(self, video_id: str = "rock_vid_01"):
        self.video_id = video_id
        self.calls: list[tuple[str | None, str | None]] = []

    def tocar_musica_service(self, musica: str | None, cantor: str | None):
        self.calls.append((musica, cantor))
        return {"video_id": self.video_id}


def _build_real_ai_service(
    provider: BaseAIProvider,
    prompt_builder: PromptBuilder | None = None,
    max_history_chars: int = 4000,
    max_memories: int = 5,
) -> AIService:
    return AIService(
        provider=provider,
        paser=IAResponseParser(),
        prompt_builder=prompt_builder or PromptBuilder("AGENT.md", "CONTRATO_IA.md"),
        timezone_name="America/Sao_Paulo",
        clock=lambda: FIXED_NOW,
        max_history_chars=max_history_chars,
        max_memories=max_memories,
    )


@pytest.fixture()
def client():
    """App FastAPI local com todas as rotas da Fase 4 em SQLite em memória (StaticPool)."""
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
    test_app.include_router(conversation_router)
    test_app.include_router(memory_router)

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


def test_identificacao_conversa_gera_uuid_e_reutiliza_mesmo_id(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    provider = RecordingStubProvider(
        [
            json.dumps({"type": "conversation", "message": "Oi Alice!", "command": None}),
            json.dumps({"type": "conversation", "message": "Tudo ótimo!", "command": None}),
        ]
    )
    ai_service = _build_real_ai_service(provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    r1 = client.post("/commands/", headers=headers, json={"text": "Olá Atlas"})
    assert r1.status_code == 200
    conv_id = r1.json()["conversation_id"]
    assert conv_id is not None
    parsed_uuid = uuid.UUID(conv_id)
    assert str(parsed_uuid) == conv_id

    r2 = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Tudo bem?", "conversation_id": conv_id},
    )
    assert r2.status_code == 200
    assert r2.json()["conversation_id"] == conv_id

    convs = client.get("/conversations/", headers=headers)
    assert convs.status_code == 200
    assert len(convs.json()) == 1
    assert convs.json()[0]["id"] == conv_id

    msgs = client.get(f"/conversations/{conv_id}/messages", headers=headers)
    assert msgs.status_code == 200
    assert [m["role"] for m in msgs.json()] == ["user", "assistant", "user", "assistant"]


def test_continuidade_multiturno_clarification_para_lembrete_e_musica(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    fake_music = FakeMusicService(video_id="tempo_perdido_id")
    monkeypatch.setattr(command_routes.dispatcher, "music_service", fake_music)

    # Fluxo 1: lembrete em 2 turnos (clarification -> action)
    provider_lembrete = RecordingStubProvider(
        [
            json.dumps(
                {
                    "type": "clarification",
                    "message": "Você prefere às 08:00 ou às 20:00?",
                    "command": None,
                }
            ),
            json.dumps(
                {
                    "type": "action",
                    "message": "Vou criar o lembrete para estudar inglês amanhã às 20:00.",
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
    ai_lembrete = _build_real_ai_service(provider_lembrete)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_lembrete)

    t1 = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Me lembra de estudar inglês amanhã às 8"},
    )
    assert t1.status_code == 200
    assert t1.json()["tipo"] == "clarification"
    conv_lembrete_id = t1.json()["conversation_id"]

    convs_mid = client.get("/conversations/", headers=headers).json()
    assert convs_mid[0]["awaiting_clarification"] is True

    t2 = client.post(
        "/commands/",
        headers=headers,
        json={"text": "às 20 horas", "conversation_id": conv_lembrete_id},
    )
    assert t2.status_code == 200
    body_t2 = t2.json()
    assert body_t2["tipo"] == "lembrete"
    assert body_t2["acao"] == "criar"
    assert body_t2["conversation_id"] == conv_lembrete_id
    assert body_t2["dados"]["title"] == "Estudar inglês"
    assert body_t2["dados"]["remind_at"] == "2026-12-04T20:00:00"

    # Prompt do Turno 2 deve conter o histórico do Turno 1
    prompt_t2 = provider_lembrete.prompts[1]
    assert "Histórico recente da conversa:" in prompt_t2
    assert "- Usuário: Me lembra de estudar inglês amanhã às 8" in prompt_t2
    assert "- Atlas (clarification): Você prefere às 08:00 ou às 20:00?" in prompt_t2

    convs_end = client.get("/conversations/", headers=headers).json()
    assert convs_end[0]["awaiting_clarification"] is False

    # Fluxo 2: música em múltiplas etapas (pedido vago -> artista -> música específica)
    provider_musica = RecordingStubProvider(
        [
            json.dumps(
                {
                    "type": "clarification",
                    "message": "Qual música ou artista você deseja ouvir?",
                    "command": None,
                }
            ),
            json.dumps(
                {
                    "type": "action",
                    "message": "Tocando Tempo Perdido de Legião Urbana.",
                    "command": {
                        "type": "musica",
                        "action": "tocar",
                        "data": {"musica": "Tempo Perdido", "artist": "Legião Urbana"},
                    },
                }
            ),
        ]
    )
    ai_musica = _build_real_ai_service(provider_musica)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_musica)

    m1 = client.post("/commands/", headers=headers, json={"text": "Coloca uma música aí"})
    assert m1.status_code == 200
    assert m1.json()["tipo"] == "clarification"
    conv_music_id = m1.json()["conversation_id"]
    assert conv_music_id != conv_lembrete_id

    m2 = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Tempo Perdido de Legião Urbana", "conversation_id": conv_music_id},
    )
    assert m2.status_code == 200
    assert m2.json()["tipo"] == "musica"
    assert m2.json()["acao"] == "tocar"
    assert m2.json()["musica_id"]["video_id"] == "tempo_perdido_id"
    assert "Coloca uma música aí" in provider_musica.prompts[1]


def test_isolamento_entre_conversas_do_mesmo_usuario_e_ownership_cruzado(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token_a = _create_user_and_login(client, "Alice", "alice@example.com")
    _, token_b = _create_user_and_login(client, "Bob", "bob@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    provider = RecordingStubProvider(
        [
            json.dumps({"type": "conversation", "message": "Anotado sobre viagem.", "command": None}),
            json.dumps({"type": "conversation", "message": "Anotado sobre trabalho.", "command": None}),
            json.dumps({"type": "conversation", "message": "Continuando viagem.", "command": None}),
        ]
    )
    ai_service = _build_real_ai_service(provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    c1 = client.post(
        "/commands/",
        headers=headers_a,
        json={"text": "Assunto secreto da conversa um sobre viagem"},
    ).json()["conversation_id"]

    c2 = client.post(
        "/commands/",
        headers=headers_a,
        json={"text": "Assunto diferente da conversa dois sobre trabalho"},
    ).json()["conversation_id"]

    assert c1 != c2

    # Novo turno na conversa 1 NÃO deve incluir mensagens da conversa 2
    client.post(
        "/commands/",
        headers=headers_a,
        json={"text": "Me dê mais detalhes", "conversation_id": c1},
    )
    prompt_c1_turn2 = provider.prompts[2]
    assert "conversa um sobre viagem" in prompt_c1_turn2
    assert "conversa dois sobre trabalho" not in prompt_c1_turn2

    # Usuário B não acessa conversas da Alice (403) nem recebe 404 para UUID inexistente
    assert (
        client.post(
            "/commands/",
            headers=headers_b,
            json={"text": "Tentativa cruzada", "conversation_id": c1},
        ).status_code
        == 403
    )
    assert client.get(f"/conversations/{c1}/messages", headers=headers_b).status_code == 403
    assert client.delete(f"/conversations/{c1}", headers=headers_b).status_code == 403
    assert client.get("/conversations/", headers=headers_b).json() == []
    assert client.get(f"/conversations/{uuid.uuid4()}/messages", headers=headers_a).status_code == 404


def test_limites_historico_por_quantidade_e_max_chars(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Parte 1: limite padrão por quantidade (CONVERSATION_HISTORY_LIMIT = 12 -> 6 turnos anteriores)
    provider = RecordingStubProvider(
        json.dumps({"type": "conversation", "message": "Ok.", "command": None})
    )
    ai_service = _build_real_ai_service(provider, max_history_chars=4000)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    conv_id = None
    for idx in range(1, 9):
        payload = {"text": f"MSG_{idx}_" + ("x" * 10)}
        if conv_id is not None:
            payload["conversation_id"] = conv_id
        resp = client.post("/commands/", headers=headers, json=payload)
        assert resp.status_code == 200
        conv_id = resp.json()["conversation_id"]

    # No Turno 8 existem 14 mensagens anteriores (7 turnos); limit=12 descarta o Turno 1 e preserva Turnos 2..7
    last_prompt = provider.prompts[-1]
    assert "MSG_1_" not in last_prompt
    assert "MSG_2_" in last_prompt
    assert "MSG_7_" in last_prompt
    assert last_prompt.index("MSG_2_") < last_prompt.index("MSG_7_")

    # Parte 2: limite por caracteres no AIService (max_history_chars = 140) preserva só as mais recentes
    provider_chars = RecordingStubProvider(
        json.dumps({"type": "conversation", "message": "Certo.", "command": None})
    )
    ai_chars = _build_real_ai_service(provider_chars, max_history_chars=140)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_chars)

    conv_chars_id = None
    for idx in range(1, 4):
        payload = {"text": f"LONGA_{idx}_" + ("y" * 55)}
        if conv_chars_id is not None:
            payload["conversation_id"] = conv_chars_id
        resp = client.post("/commands/", headers=headers, json=payload)
        assert resp.status_code == 200
        conv_chars_id = resp.json()["conversation_id"]

    prompt_chars = provider_chars.prompts[-1]
    assert "LONGA_1_" not in prompt_chars
    assert "LONGA_2_" in prompt_chars


def test_memoria_extracao_relevancia_limite_e_expiracao(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    fake_music = FakeMusicService(video_id="rock_123")
    monkeypatch.setattr(command_routes.dispatcher, "music_service", fake_music)

    provider = RecordingStubProvider(
        [
            json.dumps(
                {
                    "type": "conversation",
                    "message": "Prazer, Isaias! Anotei sua preferência por rock.",
                    "command": None,
                }
            ),
            json.dumps(
                {
                    "type": "action",
                    "message": "Tocando rock!",
                    "command": {
                        "type": "musica",
                        "action": "tocar",
                        "data": {"musica": "Tempo Perdido", "artist": "Legião Urbana"},
                    },
                }
            ),
        ]
    )
    ai_service = _build_real_ai_service(provider, max_memories=5)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    # 1. Extração automática de identidade e preferência
    r1 = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Meu nome é Isaias e prefiro música rock"},
    )
    assert r1.status_code == 200

    memories_list = client.get("/memories/", headers=headers).json()
    contents = [m["content"] for m in memories_list]
    assert any("Isaias" in c for c in contents)
    assert any("música rock" in c for c in contents)

    # 2. Cria mais 5 memórias não relacionadas + 1 memória expirada (muito relevante, mas vencida!)
    unrelated = [
        ("cafe", "Prefere café sem açúcar"),
        ("clima", "Gosta de dias chuvosos"),
        ("cor", "Cor favorita é azul"),
        ("esporte", "Pratica corrida aos sábados"),
        ("leitura", "Lê livros de arquitetura"),
    ]
    for key, text in unrelated:
        resp_m = client.post(
            "/memories/",
            headers=headers,
            json={"category": "preferencia", "memory_key": key, "content": text},
        )
        assert resp_m.status_code == 201

    expired_at = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    resp_exp = client.post(
        "/memories/",
        headers=headers,
        json={
            "category": "preferencia",
            "memory_key": "rock_expirado",
            "content": "Banda de rock expirada que não pode aparecer",
            "expires_at": expired_at,
        },
    )
    assert resp_exp.status_code == 201

    # 3. Consulta relacionada a música rock: injeta no máximo 5 memórias, prioriza rock e descarta expirada
    r2 = client.post(
        "/commands/",
        headers=headers,
        json={"text": "Coloca uma música de rock para mim"},
    )
    assert r2.status_code == 200
    prompt_musica = provider.prompts[1]
    assert "Memórias relevantes do usuário:" in prompt_musica
    assert "música rock" in prompt_musica
    assert "Banda de rock expirada" not in prompt_musica

    bloco_memorias = prompt_musica.split("Memórias relevantes do usuário:\n")[1].split(
        "\n\nMensagem do usuário:"
    )[0]
    linhas_memoria = [line for line in bloco_memorias.splitlines() if line.startswith("- [")]
    assert len(linhas_memoria) == 5


def test_privacidade_save_memory_false_private_mode_filtro_segredos_e_delecao(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token_a = _create_user_and_login(client, "Alice", "alice@example.com")
    _, token_b = _create_user_and_login(client, "Bob", "bob@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    provider = RecordingStubProvider(
        json.dumps({"type": "conversation", "message": "Entendido.", "command": None})
    )
    ai_service = _build_real_ai_service(provider)
    monkeypatch.setattr(command_routes, "get_ai_service", lambda: ai_service)

    # Memória pré-existente legítima da Alice
    mem_ok = client.post(
        "/memories/",
        headers=headers_a,
        json={"category": "fato", "memory_key": "cidade", "content": "Mora em Recife"},
    )
    assert mem_ok.status_code == 201
    mem_id = mem_ok.json()["id"]

    # 1. Filtro anti-segredos bloqueia POST /memories/ (400)
    for segredo in [
        "Meu JWT é eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.assinatura123",
        "Chave Gemini AIzaSyDummyKey1234567890123456789",
        "Token sk-proj1234567890abcdef1234",
        "minha senha é SuperSecreta123",
    ]:
        bad_mem = client.post(
            "/memories/",
            headers=headers_a,
            json={"category": "segredo", "content": segredo},
        )
        assert bad_mem.status_code == 400

    # 2. save_memory=False não grava mensagens nem extrai memórias e não injeta memórias existentes
    resp_no_save = client.post(
        "/commands/",
        headers=headers_a,
        json={"text": "Meu nome é Alice Secreta e moro em Recife", "save_memory": False},
    )
    assert resp_no_save.status_code == 200
    priv_conv_id = resp_no_save.json()["conversation_id"]
    assert client.get(f"/conversations/{priv_conv_id}/messages", headers=headers_a).json() == []
    assert "Mora em Recife" not in provider.prompts[0]
    assert len(client.get("/memories/", headers=headers_a).json()) == 1

    # 3. Conversa explícita com private_mode=True também bloqueia persistência e injeção
    conv_priv = client.post(
        "/conversations/",
        headers=headers_a,
        json={"title": "Sessão Privada", "private_mode": True},
    )
    assert conv_priv.status_code == 201
    explicit_priv_id = conv_priv.json()["id"]

    resp_priv_mode = client.post(
        "/commands/",
        headers=headers_a,
        json={
            "text": "Eu gosto de jazz instrumental",
            "conversation_id": explicit_priv_id,
            "save_memory": True,
        },
    )
    assert resp_priv_mode.status_code == 200
    assert client.get(f"/conversations/{explicit_priv_id}/messages", headers=headers_a).json() == []
    assert "Mora em Recife" not in provider.prompts[1]
    assert len(client.get("/memories/", headers=headers_a).json()) == 1

    # 4. Conversa normal sanitiza segredos no histórico e ignora extração de memória com segredo
    resp_secret_turn = client.post(
        "/commands/",
        headers=headers_a,
        json={
            "text": "Meu nome é Alice e minha senha é Segredo999 token AIzaSyDummyKey1234567890123456789",
        },
    )
    assert resp_secret_turn.status_code == 200
    normal_conv_id = resp_secret_turn.json()["conversation_id"]
    msgs_normal = client.get(f"/conversations/{normal_conv_id}/messages", headers=headers_a).json()
    assert len(msgs_normal) == 2
    assert "[CONTEUDO_SENSIVEL_OMITIDO]" in msgs_normal[0]["content"]
    assert "Segredo999" not in msgs_normal[0]["content"]
    assert "AIzaSyDummyKey" not in msgs_normal[0]["content"]
    assert len(client.get("/memories/", headers=headers_a).json()) == 1

    # 5. Ownership em DELETE /memories/{id} e DELETE /conversations/{id}, além de deleção pelo dono
    assert client.delete(f"/memories/{mem_id}", headers=headers_b).status_code == 403
    assert client.delete("/memories/99999", headers=headers_a).status_code == 404

    assert client.delete(f"/memories/{mem_id}", headers=headers_a).status_code == 204
    assert client.get("/memories/", headers=headers_a).json() == []

    # Cria duas memórias e apaga todas com DELETE /memories/
    client.post("/memories/", headers=headers_a, json={"content": "Fato 1"})
    client.post("/memories/", headers=headers_a, json={"content": "Fato 2"})
    assert len(client.get("/memories/", headers=headers_a).json()) == 2
    assert client.delete("/memories/", headers=headers_a).status_code == 204
    assert client.get("/memories/", headers=headers_a).json() == []

    # Deleta conversa e confirma remoção (404 ao consultar depois)
    assert client.delete(f"/conversations/{normal_conv_id}", headers=headers_a).status_code == 204
    assert (
        client.get(f"/conversations/{normal_conv_id}/messages", headers=headers_a).status_code
        == 404
    )
