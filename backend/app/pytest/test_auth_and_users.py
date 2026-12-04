import os
from datetime import timedelta

import jwt as pyjwt
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-bytes-long")

from backend.app.database.base import Base
from backend.app.database.connection import get_db
from backend.app.models.reminder import Reminder  # noqa: F401
from backend.app.models.user import User  # noqa: F401
from backend.app.routes.auth_routes import router as auth_router
from backend.app.routes.user_routes import router as user_router
from backend.app.security.jwt import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    ALGORITHM,
    SECRET_KEY,
    create_access_token,
)


@pytest.fixture()
def client():
    """Cria app FastAPI isolado com banco SQLite em memória sem tocar o PostgreSQL real."""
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

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    test_app.dependency_overrides[get_db] = override_get_db

    with TestClient(test_app) as test_client:
        yield test_client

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
    user_data = create_resp.json()

    login_resp = client.post(
        "/auth/login",
        json={"email": email, "password": password},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    return user_data, token


def test_create_access_token_inclui_exp_padrao_7_dias():
    assert ACCESS_TOKEN_EXPIRE_MINUTES == 10080

    token = create_access_token(user_id=42)
    payload = pyjwt.decode(
        token,
        SECRET_KEY,
        algorithms=[ALGORITHM],
        options={"require": ["exp", "sub", "iat"]},
    )

    assert payload["sub"] == "42"
    duracao_segundos = payload["exp"] - payload["iat"]
    assert duracao_segundos == pytest.approx(10080 * 60, abs=5)


def test_auth_me_rejeita_token_expirado(client: TestClient):
    token_expirado = create_access_token(
        user_id=1,
        expires_delta=timedelta(seconds=-10),
    )
    resp = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token_expirado}"},
    )
    assert resp.status_code == 401


def test_auth_me_rejeita_token_sem_claim_exp(client: TestClient):
    token_legado = pyjwt.encode({"sub": "1"}, SECRET_KEY, algorithm=ALGORITHM)
    resp = client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token_legado}"},
    )
    assert resp.status_code == 401


def test_endpoints_users_bloqueiam_acesso_anonimo(client: TestClient):
    assert client.get("/users/").status_code in (401, 403)
    assert client.get("/users/1").status_code in (401, 403)
    assert client.put("/users/1", json={"name": "X", "email": "x@example.com"}).status_code in (401, 403)
    assert client.delete("/users/1").status_code in (401, 403)


def test_cadastro_email_duplicado_retorna_409(client: TestClient):
    _create_user_and_login(client, "Alice", "alice@example.com")
    resp = client.post(
        "/users/",
        json={"name": "Alice 2", "email": "alice@example.com", "password": "OutraSenha!123"},
    )
    assert resp.status_code == 409


def test_isolamento_e_ownership_entre_usuarios(client: TestClient):
    user_a, token_a = _create_user_and_login(client, "Alice", "alice@example.com")
    user_b, _ = _create_user_and_login(client, "Bob", "bob@example.com")

    headers_a = {"Authorization": f"Bearer {token_a}"}

    me_resp = client.get("/auth/me", headers=headers_a)
    assert me_resp.status_code == 200
    assert me_resp.json()["user_id"] == user_a["id"]

    list_resp = client.get("/users/", headers=headers_a)
    assert list_resp.status_code == 200
    lista = list_resp.json()
    assert len(lista) == 1
    assert lista[0]["id"] == user_a["id"]
    assert lista[0]["email"] == "alice@example.com"

    assert client.get(f"/users/{user_b['id']}", headers=headers_a).status_code == 403
    assert (
        client.put(
            f"/users/{user_b['id']}",
            headers=headers_a,
            json={"name": "Hack", "email": "hack@example.com"},
        ).status_code
        == 403
    )
    assert client.delete(f"/users/{user_b['id']}", headers=headers_a).status_code == 403


def test_proprio_usuario_atualiza_valida_conflito_e_deleta_conta(client: TestClient):
    user_a, token_a = _create_user_and_login(client, "Alice", "alice@example.com")
    _create_user_and_login(client, "Bob", "bob@example.com")
    headers_a = {"Authorization": f"Bearer {token_a}"}

    update_ok = client.put(
        f"/users/{user_a['id']}",
        headers=headers_a,
        json={"name": "Alice Atualizada", "email": "alice.nova@example.com"},
    )
    assert update_ok.status_code == 200
    assert update_ok.json()["name"] == "Alice Atualizada"
    assert update_ok.json()["email"] == "alice.nova@example.com"

    update_conflict = client.put(
        f"/users/{user_a['id']}",
        headers=headers_a,
        json={"name": "Alice", "email": "bob@example.com"},
    )
    assert update_conflict.status_code == 409

    delete_ok = client.delete(f"/users/{user_a['id']}", headers=headers_a)
    assert delete_ok.status_code == 204

    get_after_delete = client.get(f"/users/{user_a['id']}", headers=headers_a)
    assert get_after_delete.status_code == 404


@pytest.mark.parametrize(
    "senha_fraca",
    [
        "",
        "Curta!1",
        "todasminusculas!1",
        "TODASMAIUSCULAS!1",
        "SemNumero!Aa",
        "SemEspecial123",
    ],
)
def test_cadastro_rejeita_senhas_fracas(client: TestClient, senha_fraca: str):
    resp = client.post(
        "/users/",
        json={
            "name": "Alice",
            "email": "alice.fraca@example.com",
            "password": senha_fraca,
        },
    )
    assert resp.status_code == 422


def test_cadastro_rejeita_nome_vazio_ou_espacos(client: TestClient):
    resp = client.post(
        "/users/",
        json={
            "name": "   ",
            "email": "alice.nome@example.com",
            "password": "SenhaForte!123",
        },
    )
    assert resp.status_code == 422


def test_cadastro_email_duplicado_com_variacao_maiusculas_e_espacos_retorna_409(
    client: TestClient,
):
    _create_user_and_login(client, "Alice", "alice@example.com")
    resp = client.post(
        "/users/",
        json={
            "name": "Alice Duplicada",
            "email": "  Alice@Example.COM  ",
            "password": "OutraSenha!123",
        },
    )
    assert resp.status_code == 409


def test_login_aceita_email_com_variacao_maiusculas_e_espacos(client: TestClient):
    _create_user_and_login(client, "Alice", "alice@example.com")
    resp = client.post(
        "/auth/login",
        json={"email": "  ALICE@EXAMPLE.COM  ", "password": "SenhaForte!123"},
    )
    assert resp.status_code == 200
    assert "access_token" in resp.json()
