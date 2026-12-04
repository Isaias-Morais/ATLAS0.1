import os

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.database.connection import get_db
from backend.app.routes import command_routes
from backend.app.schemas.ai_interpretation_schema import Interpretation_AI
from backend.app.schemas.command_scherma import CommandResponse, CommandSchema
from backend.app.security.auth import get_current_user_id


class FakeAIService:
    """Serviço de IA simulado para testes isolados da rota /commands/."""

    def __init__(self, interpretation):
        self.interpretation = interpretation

    async def generate(self, prompt: str):
        return self.interpretation


def fake_get_db():
    return None


def fake_get_user():
    return 1


@pytest.fixture
def client():
    """Cria app FastAPI local apenas com command_routes, sem disparar startup/create_all."""
    test_app = FastAPI()
    test_app.include_router(command_routes.router)
    test_app.dependency_overrides[get_db] = fake_get_db
    test_app.dependency_overrides[get_current_user_id] = fake_get_user

    with TestClient(test_app) as test_client:
        yield test_client

    test_app.dependency_overrides.clear()


# 1. Testa uma conversa comum
def test_command_conversation(client, monkeypatch):
    interpretation = Interpretation_AI(
        type="conversation",
        message="Olá! Como posso ajudar?",
        command=None,
    )

    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interpretation),
    )
    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: None,
    )

    response = client.post("/commands/", json={"text": "Olá Atlas"})

    assert response.status_code == 200
    assert response.json() == {
        "tipo": "conversa",
        "acao": None,
        "mensagem": "Olá! Como posso ajudar?",
        "dados": None,
        "musica_id": None,
        "conversation_id": None,
    }


# 2. Testa quando a IA precisa de esclarecimento
def test_command_clarification(client, monkeypatch):
    interpretation = Interpretation_AI(
        type="clarification",
        message="Qual horário você deseja?",
        command=None,
    )

    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interpretation),
    )
    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: None,
    )

    response = client.post("/commands/", json={"text": "Crie um lembrete"})

    assert response.status_code == 200
    assert response.json() == {
        "tipo": "clarification",
        "acao": None,
        "mensagem": "Qual horário você deseja?",
        "dados": None,
        "musica_id": None,
        "conversation_id": None,
    }


# 3. Testa quando a IA identifica uma ação
def test_command_action(client, monkeypatch):
    fake_command = CommandSchema.model_construct()
    expected_response = CommandResponse(
        tipo="lembrete",
        acao="listar",
        mensagem="Nenhum lembrete encontrado.",
        dados=[],
    )

    interpretation = Interpretation_AI.model_construct(
        type="action",
        message="Vou executar essa ação.",
        command=fake_command,
    )

    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interpretation),
    )
    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: None,
    )
    monkeypatch.setattr(
        command_routes.validator,
        "validate",
        lambda command: command,
    )
    monkeypatch.setattr(
        command_routes.dispatcher,
        "dispatch",
        lambda **kwargs: expected_response,
    )

    response = client.post("/commands/", json={"text": "Faça alguma ação"})

    assert response.status_code == 200
    assert response.json() == {
        "tipo": "lembrete",
        "acao": "listar",
        "mensagem": "Nenhum lembrete encontrado.",
        "dados": [],
        "musica_id": None,
        "conversation_id": None,
    }


def test_command_action_without_command(client, monkeypatch):
    interpretation = Interpretation_AI.model_construct(
        type="action",
        message="Vou executar essa ação.",
        command=None,
    )

    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interpretation),
    )
    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: None,
    )

    dispatcher_called = False

    def fake_dispatcher(**kwargs):
        nonlocal dispatcher_called
        dispatcher_called = True
        return CommandResponse(
            tipo="lembrete",
            acao="listar",
            mensagem="ok",
            dados=[],
        )

    monkeypatch.setattr(
        command_routes.dispatcher,
        "dispatch",
        fake_dispatcher,
    )

    response = client.post("/commands/", json={"text": "Faça alguma ação"})

    assert response.status_code == 400
    assert response.json()["detail"] == "Nenhum comando válido foi identificado."
    assert dispatcher_called is False


def test_command_validator_rejects_command(client, monkeypatch):
    fake_command = CommandSchema.model_construct()

    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: fake_command,
    )

    def fake_validate(command):
        raise ValueError("Comando inválido para teste.")

    monkeypatch.setattr(
        command_routes.validator,
        "validate",
        fake_validate,
    )

    dispatcher_called = False

    def fake_dispatcher(**kwargs):
        nonlocal dispatcher_called
        dispatcher_called = True
        return CommandResponse(
            tipo="lembrete",
            acao="listar",
            mensagem="ok",
            dados=[],
        )

    monkeypatch.setattr(
        command_routes.dispatcher,
        "dispatch",
        fake_dispatcher,
    )

    response = client.post("/commands/", json={"text": "Comando inválido"})

    assert response.status_code == 400
    assert response.json()["detail"] == "Comando inválido para teste."
    assert dispatcher_called is False


def test_interpreter_priority_over_ai(client, monkeypatch):
    fake_command = CommandSchema.model_construct()
    expected_response = CommandResponse(
        tipo="lembrete",
        acao="criar",
        mensagem="Lembrete 'estudar Python' criado com sucesso.",
        dados={"id": 1, "title": "estudar Python"},
    )

    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: fake_command,
    )

    def fake_ai_service():
        raise AssertionError("A IA não deveria ser chamada!")

    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        fake_ai_service,
    )
    monkeypatch.setattr(
        command_routes.validator,
        "validate",
        lambda command: command,
    )
    monkeypatch.setattr(
        command_routes.dispatcher,
        "dispatch",
        lambda **kwargs: expected_response,
    )

    response = client.post(
        "/commands/",
        json={"text": "criar lembrete estudar Python"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "tipo": "lembrete",
        "acao": "criar",
        "mensagem": "Lembrete 'estudar Python' criado com sucesso.",
        "dados": {"id": 1, "title": "estudar Python"},
        "musica_id": None,
        "conversation_id": None,
    }


@pytest.mark.parametrize("texto_vazio", ["", "   ", "\n\t  "])
def test_command_vazio_ou_espacos_retorna_400_sem_acionar_ia_ou_dispatcher(
    client, monkeypatch, texto_vazio
):
    def fail_interpret(text):
        raise AssertionError("Interpreter não deveria ser chamado para texto vazio!")

    def fail_ai_service():
        raise AssertionError("AIService não deveria ser chamado para texto vazio!")

    def fail_dispatch(**kwargs):
        raise AssertionError("Dispatcher não deveria ser chamado para texto vazio!")

    monkeypatch.setattr(command_routes.interpreter, "interpret", fail_interpret)
    monkeypatch.setattr(command_routes, "get_ai_service", fail_ai_service)
    monkeypatch.setattr(command_routes.dispatcher, "dispatch", fail_dispatch)

    response = client.post("/commands/", json={"text": texto_vazio})

    assert response.status_code == 400
    assert response.json()["detail"] == "O comando não pode estar vazio."
