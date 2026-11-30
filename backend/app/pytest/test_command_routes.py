
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.routes import command_routes
from backend.app.schemas.ai_interpretation_schema import Interpretation_AI
from backend.app.schemas.command_scherma import CommandSchema
from backend.app.database.connection import get_db
from backend.app.security.auth import get_current_user_id


# Serviço de IA simulado
class FakeAIService:

    def __init__(self, interpretation):
        self.interpretation = interpretation

    async def generate(self, prompt: str):
        return self.interpretation


# Dependências falsas
def fake_get_db():
    return None


def fake_get_user():
    return 1


@pytest.fixture
def client():

    app.dependency_overrides[get_db] = fake_get_db
    app.dependency_overrides[get_current_user_id] = fake_get_user

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


# 1. Testa uma conversa comum
def test_command_conversation(client, monkeypatch):

    interpretation = Interpretation_AI(
        type="conversation",
        message="Olá! Como posso ajudar?",
        command=None
    )

    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interpretation)
    )

    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: None
    )

    response = client.post(
        "/commands/",
        json={"text": "Olá Atlas"}
    )

    assert response.status_code == 200
    assert response.json() == {
        "tipo": "conversa",
        "mensagem": "Olá! Como posso ajudar?"
    }


# 2. Testa quando a IA precisa de esclarecimento
def test_command_clarification(client, monkeypatch):

    interpretation = Interpretation_AI(
        type="clarification",
        message="Qual horário você deseja?",
        command=None
    )

    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interpretation)
    )

    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: None
    )

    response = client.post(
        "/commands/",
        json={"text": "Crie um lembrete"}
    )

    assert response.status_code == 200
    assert response.json() == {
        "tipo": "clarification",
        "mensagem": "Qual horário você deseja?"
    }


# 3. Testa quando a IA identifica uma ação
def test_command_action(client, monkeypatch):

    fake_command = CommandSchema.model_construct()

    interpretation = Interpretation_AI.model_construct(
        type="action",
        message="Vou executar essa ação.",
        command=fake_command
    )

    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interpretation)
    )

    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: None
    )

    monkeypatch.setattr(
        command_routes.validator,
        "validate",
        lambda command: command
    )

    monkeypatch.setattr(
        command_routes.dispatcher,
        "dispatch",
        lambda **kwargs: {"status": "executado"}
    )

    response = client.post(
        "/commands/",
        json={"text": "Faça alguma ação"}
    )

    assert response.status_code == 200
    assert response.json() == {"status": "executado"}

def test_command_action_without_command(client, monkeypatch):

    interpretation = Interpretation_AI.model_construct(
        type="action",
        message="Vou executar essa ação.",
        command=None
    )

    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        lambda: FakeAIService(interpretation)
    )

    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: None
    )

    dispatcher_called = False

    def fake_dispatcher(**kwargs):
        nonlocal dispatcher_called
        dispatcher_called = True
        return {"status": "executado"}

    monkeypatch.setattr(
        command_routes.dispatcher,
        "dispatch",
        fake_dispatcher
    )

    response = client.post(
        "/commands/",
        json={"text": "Faça alguma ação"}
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Nenhum comando válido foi identificado."
    assert dispatcher_called is False

def test_command_validator_rejects_command(client, monkeypatch):

    fake_command = CommandSchema.model_construct()

    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: fake_command
    )

    def fake_validate(command):
        raise ValueError("Comando inválido para teste.")

    monkeypatch.setattr(
        command_routes.validator,
        "validate",
        fake_validate
    )

    dispatcher_called = False

    def fake_dispatcher(**kwargs):
        nonlocal dispatcher_called
        dispatcher_called = True
        return {"status": "executado"}

    monkeypatch.setattr(
        command_routes.dispatcher,
        "dispatch",
        fake_dispatcher
    )

    response = client.post(
        "/commands/",
        json={"text": "Comando inválido"}
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Comando inválido para teste."
    assert dispatcher_called is False


def test_interpreter_priority_over_ai(client, monkeypatch):

    fake_command = CommandSchema.model_construct()

    # Simula o Interpreter reconhecendo o comando
    monkeypatch.setattr(
        command_routes.interpreter,
        "interpret",
        lambda text: fake_command
    )

    # Se a IA for chamada, o teste deve falhar
    def fake_ai_service():
        raise AssertionError("A IA não deveria ser chamada!")

    monkeypatch.setattr(
        command_routes,
        "get_ai_service",
        fake_ai_service
    )

    # Simula validação
    monkeypatch.setattr(
        command_routes.validator,
        "validate",
        lambda command: command
    )

    # Simula execução
    monkeypatch.setattr(
        command_routes.dispatcher,
        "dispatch",
        lambda **kwargs: {"status": "executado"}
    )

    response = client.post(
        "/commands/",
        json={"text": "criar lembrete estudar Python"}
    )

    assert response.status_code == 200
    assert response.json() == {"status": "executado"}