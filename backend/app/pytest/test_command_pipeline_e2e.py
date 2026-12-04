import os
from datetime import timedelta

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.database.base import Base
from backend.app.database.connection import get_db
from backend.app.models.reminder import Reminder  # noqa: F401
from backend.app.models.user import User  # noqa: F401
from backend.app.routes import command_routes
from backend.app.routes.auth_routes import router as auth_router
from backend.app.routes.user_routes import router as user_router
from backend.app.schemas.ai_interpretation_schema import Interpretation_AI
from backend.app.schemas.command_scherma import (
    CommandSchema,
    MusicCommandData,
    ReminderCommandData,
)
from backend.app.security.jwt import create_access_token


class FakeAIService:
    """Serviço de IA simulado para acionar o pipeline real de validação e execução."""

    def __init__(self, interpretation: Interpretation_AI):
        self.interpretation = interpretation

    async def generate(self, prompt: str) -> Interpretation_AI:
        return self.interpretation


class FakeMusicService:
    """Serviço de música simulado sem chamadas externas à API do YouTube."""

    def __init__(self, video_id: str = "dQw4w9WgXcQ"):
        self.video_id = video_id
        self.calls: list[tuple[str | None, str | None]] = []

    def tocar_musica_service(self, musica: str | None, cantor: str | None):
        self.calls.append((musica, cantor))
        return {"video_id": self.video_id}


@pytest.fixture()
def client():
    """Cria app FastAPI isolado com SQLite em memória, sem tocar o PostgreSQL real."""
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


def test_commands_bloqueia_anonimo_e_token_expirado(client: TestClient):
    anon_resp = client.post("/commands/", json={"text": "listar lembretes"})
    assert anon_resp.status_code in (401, 403)

    token_expirado = create_access_token(
        user_id=1,
        expires_delta=timedelta(seconds=-10),
    )
    exp_resp = client.post(
        "/commands/",
        headers={"Authorization": f"Bearer {token_expirado}"},
        json={"text": "listar lembretes"},
    )
    assert exp_resp.status_code == 401


def test_pipeline_completo_lembretes_criar_listar_atualizar_deletar(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    user, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Criar lembrete via Interpreter real -> Validator -> Dispatcher -> SQLite
    create_resp = client.post(
        "/commands/",
        headers=headers,
        json={"text": "criar lembrete estudar Python amanhã às 14:30"},
    )
    assert create_resp.status_code == 200
    create_body = create_resp.json()
    assert create_body["tipo"] == "lembrete"
    assert create_body["acao"] == "criar"
    assert "estudar python" in create_body["mensagem"].lower()
    assert create_body["musica_id"] is None
    created_reminder = create_body["dados"]
    assert created_reminder["user_id"] == user["id"]
    assert created_reminder["title"] == "estudar python"
    assert created_reminder["completed"] is False
    reminder_id = created_reminder["id"]

    # 2. Listar lembretes via Interpreter real
    list_resp = client.post(
        "/commands/",
        headers=headers,
        json={"text": "listar lembretes"},
    )
    assert list_resp.status_code == 200
    list_body = list_resp.json()
    assert list_body["tipo"] == "lembrete"
    assert list_body["acao"] == "listar"
    assert list_body["mensagem"] == "1 lembrete(s) encontrado(s)."
    assert list_body["musica_id"] is None
    assert len(list_body["dados"]) == 1
    assert list_body["dados"][0]["id"] == reminder_id

    # 3. Atualizar lembrete com todos os campos esperados pelo update_reminder_service atual
    update_interpretation = Interpretation_AI(
        type="action",
        message="Vou atualizar o lembrete.",
        command=CommandSchema(
            type="lembrete",
            action="atualizar",
            data=ReminderCommandData(
                reminder_id=reminder_id,
                title="Estudar FastAPI",
                description="Revisar contratos",
                remind_at="2026-12-05T16:00:00",
                completed=True,
            ),
        ),
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(update_interpretation),
    )

    update_resp = client.post(
        "/commands/",
        headers=headers,
        json={"text": "marque meu lembrete como concluído e renomeie para Estudar FastAPI"},
    )
    assert update_resp.status_code == 200
    update_body = update_resp.json()
    assert update_body["tipo"] == "lembrete"
    assert update_body["acao"] == "atualizar"
    assert update_body["mensagem"] == "Lembrete 'Estudar FastAPI' atualizado com sucesso."
    assert update_body["musica_id"] is None
    assert update_body["dados"]["id"] == reminder_id
    assert update_body["dados"]["title"] == "Estudar FastAPI"
    assert update_body["dados"]["description"] == "Revisar contratos"
    assert update_body["dados"]["completed"] is True

    # 4. Deletar lembrete via Interpreter real
    delete_resp = client.post(
        "/commands/",
        headers=headers,
        json={"text": f"deletar lembrete {reminder_id}"},
    )
    assert delete_resp.status_code == 200
    delete_body = delete_resp.json()
    assert isinstance(delete_body["conversation_id"], str) and delete_body["conversation_id"]
    assert delete_body == {
        "tipo": "lembrete",
        "acao": "deletar",
        "mensagem": "Lembrete removido com sucesso.",
        "dados": {"reminder_id": reminder_id},
        "musica_id": None,
        "conversation_id": delete_body["conversation_id"],
    }

    # 5. Confirmar lista vazia após exclusão
    list_after = client.post(
        "/commands/",
        headers=headers,
        json={"text": "listar lembretes"},
    )
    assert list_after.status_code == 200
    list_after_body = list_after.json()
    assert isinstance(list_after_body["conversation_id"], str) and list_after_body["conversation_id"]
    assert list_after_body == {
        "tipo": "lembrete",
        "acao": "listar",
        "mensagem": "Nenhum lembrete encontrado.",
        "dados": [],
        "musica_id": None,
        "conversation_id": list_after_body["conversation_id"],
    }


def test_pipeline_musica_tocar_por_musica_e_somente_artista(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    fake_music = FakeMusicService(video_id="vid_123")
    monkeypatch.setattr(command_routes.dispatcher, "music_service", fake_music)

    # Caso 1: pedido por nome da música via Interpreter
    resp_song = client.post(
        "/commands/",
        headers=headers,
        json={"text": "tocar Evidências"},
    )
    assert resp_song.status_code == 200
    body_song = resp_song.json()
    assert body_song["tipo"] == "musica"
    assert body_song["acao"] == "tocar"
    assert "None!" not in body_song["mensagem"]
    assert body_song["mensagem"] == "Tocando evidencias."
    assert body_song["dados"]["video_id"] == "vid_123"
    assert body_song["musica_id"]["video_id"] == "vid_123"

    # Caso 2: somente artist preenchido (musica=None) via fallback de IA
    artist_only_interpretation = Interpretation_AI(
        type="action",
        message="Tocando artista.",
        command=CommandSchema(
            type="musica",
            action="tocar",
            data=MusicCommandData(musica=None, artist="Legião Urbana"),
        ),
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(artist_only_interpretation),
    )

    resp_artist = client.post(
        "/commands/",
        headers=headers,
        json={"text": "coloca algo de Legião Urbana"},
    )
    assert resp_artist.status_code == 200
    body_artist = resp_artist.json()
    assert isinstance(body_artist["conversation_id"], str) and body_artist["conversation_id"]
    assert body_artist == {
        "tipo": "musica",
        "acao": "tocar",
        "mensagem": "Tocando Legião Urbana.",
        "dados": {"video_id": "vid_123"},
        "musica_id": {"video_id": "vid_123"},
        "conversation_id": body_artist["conversation_id"],
    }
    assert "None!" not in body_artist["mensagem"]
    assert fake_music.calls == [
        ("evidencias", None),
        (None, "Legião Urbana"),
    ]


def test_ownership_estrito_entre_usuarios_no_pipeline_commands(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token_a = _create_user_and_login(client, "Alice", "alice@example.com")
    _, token_b = _create_user_and_login(client, "Bob", "bob@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # Usuário A e Usuário B criam seus próprios lembretes
    resp_a = client.post(
        "/commands/",
        headers=headers_a,
        json={"text": "criar lembrete tarefa da alice amanhã às 09:00"},
    )
    assert resp_a.status_code == 200

    resp_b = client.post(
        "/commands/",
        headers=headers_b,
        json={"text": "criar lembrete segredo do bob amanhã às 10:00"},
    )
    assert resp_b.status_code == 200
    bob_reminder_id = resp_b.json()["dados"]["id"]

    # Usuário A lista lembretes: vê somente os próprios
    list_a = client.post(
        "/commands/",
        headers=headers_a,
        json={"text": "listar lembretes"},
    )
    assert list_a.status_code == 200
    dados_a = list_a.json()["dados"]
    assert len(dados_a) == 1
    assert dados_a[0]["title"] == "tarefa da alice"
    assert all(item["id"] != bob_reminder_id for item in dados_a)

    # Tentativas via Interpreter local: atualizar e deletar lembrete de B devem retornar 404
    upd_interp = client.post(
        "/commands/",
        headers=headers_a,
        json={"text": f"atualizar lembrete {bob_reminder_id} para hack amanhã às 11:00"},
    )
    assert upd_interp.status_code == 404

    del_interp = client.post(
        "/commands/",
        headers=headers_a,
        json={"text": f"deletar lembrete {bob_reminder_id}"},
    )
    assert del_interp.status_code == 404

    # Tentativas via AIService mockado apontando para reminder_id de B: também 404
    ai_update_b = Interpretation_AI(
        type="action",
        message="Atualizando.",
        command=CommandSchema(
            type="lembrete",
            action="atualizar",
            data=ReminderCommandData(
                reminder_id=bob_reminder_id,
                title="Hack via IA",
                remind_at="2026-12-05T11:00:00",
                completed=True,
            ),
        ),
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(ai_update_b),
    )
    upd_ai_resp = client.post(
        "/commands/",
        headers=headers_a,
        json={"text": "altere aquele lembrete"},
    )
    assert upd_ai_resp.status_code == 404

    ai_delete_b = Interpretation_AI(
        type="action",
        message="Deletando.",
        command=CommandSchema(
            type="lembrete",
            action="deletar",
            data=ReminderCommandData(reminder_id=bob_reminder_id),
        ),
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(ai_delete_b),
    )
    del_ai_resp = client.post(
        "/commands/",
        headers=headers_a,
        json={"text": "apague aquele lembrete"},
    )
    assert del_ai_resp.status_code == 404

    # Confirma que o lembrete de Bob permanece intacto
    list_b = client.post(
        "/commands/",
        headers=headers_b,
        json={"text": "listar lembretes"},
    )
    assert list_b.status_code == 200
    assert len(list_b.json()["dados"]) == 1
    assert list_b.json()["dados"][0]["id"] == bob_reminder_id
    assert list_b.json()["dados"][0]["title"] == "segredo do bob"


def test_bloqueio_de_comandos_invalidos_impede_execucao_no_dispatcher(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
):
    _, token = _create_user_and_login(client, "Alice", "alice@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    dispatcher_calls = 0
    original_dispatch = command_routes.dispatcher.dispatch

    def spy_dispatch(*args, **kwargs):
        nonlocal dispatcher_calls
        dispatcher_calls += 1
        return original_dispatch(*args, **kwargs)

    monkeypatch.setattr(command_routes.dispatcher, "dispatch", spy_dispatch)

    # 1. musica/tocar sem musica nem artist via IA -> 422
    interp_music_empty = Interpretation_AI.model_construct(
        type="action",
        message="Tocando.",
        command=CommandSchema.model_construct(
            type="musica",
            action="tocar",
            data=None,
        ),
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interp_music_empty),
    )
    resp_music = client.post("/commands/", headers=headers, json={"text": "toca algo aí"})
    assert resp_music.status_code == 422

    # 2a. lembrete/deletar sem ID via Interpreter -> 400
    resp_del_interp = client.post(
        "/commands/",
        headers=headers,
        json={"text": "deletar lembrete"},
    )
    assert resp_del_interp.status_code == 400

    # 2b. lembrete/deletar sem ID via IA -> 422
    interp_del_no_id = Interpretation_AI(
        type="action",
        message="Deletando.",
        command=CommandSchema(
            type="lembrete",
            action="deletar",
            data=ReminderCommandData(),
        ),
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interp_del_no_id),
    )
    resp_del_ai = client.post("/commands/", headers=headers, json={"text": "apaga esse lembrete"})
    assert resp_del_ai.status_code == 422

    # 3. ação não suportada (musica/buscar) -> 400
    interp_buscar = Interpretation_AI(
        type="action",
        message="Buscando.",
        command=CommandSchema(
            type="musica",
            action="buscar",
            data=MusicCommandData(musica="Evidências"),
        ),
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interp_buscar),
    )
    resp_buscar = client.post("/commands/", headers=headers, json={"text": "busca uma música"})
    assert resp_buscar.status_code == 400

    # 4. action da IA sem command -> 400
    interp_no_cmd = Interpretation_AI.model_construct(
        type="action",
        message="Executando.",
        command=None,
    )
    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interp_no_cmd),
    )
    resp_no_cmd = client.post("/commands/", headers=headers, json={"text": "faz isso"})
    assert resp_no_cmd.status_code == 400

    assert dispatcher_calls == 0
