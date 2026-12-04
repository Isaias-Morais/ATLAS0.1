import re

from pydantic import BaseModel, EmailStr, field_validator


# Regras compartilhadas de validação de usuário.
# Para alterar os critérios da política de senha, atualize _validate_strong_password() abaixo
# e mantenha sincronizado com validarSenhaForte() em frontend/js/auth.js.
_MAX_NAME_LENGTH = 100
_MIN_PASSWORD_LENGTH = 8


def _normalize_name(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("Nome é obrigatório.")
    if len(cleaned) > _MAX_NAME_LENGTH:
        raise ValueError(f"Nome deve ter no máximo {_MAX_NAME_LENGTH} caracteres.")
    return cleaned


def _normalize_email(value: object) -> object:
    if isinstance(value, str):
        return value.strip().lower()
    return value


def _validate_strong_password(password: str) -> str:
    faltantes: list[str] = []

    if len(password) < _MIN_PASSWORD_LENGTH:
        faltantes.append(f"pelo menos {_MIN_PASSWORD_LENGTH} caracteres")
    if not re.search(r"[A-Z]", password):
        faltantes.append("1 letra maiúscula")
    if not re.search(r"[a-z]", password):
        faltantes.append("1 letra minúscula")
    if not re.search(r"[0-9]", password):
        faltantes.append("1 número")
    if not re.search(r"[^A-Za-z0-9\s]", password):
        faltantes.append("1 caractere especial")

    if faltantes:
        raise ValueError("A senha deve conter: " + ", ".join(faltantes) + ".")

    return password


class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _normalize_name(value)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return _normalize_email(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_strong_password(value)


class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr


class UserUpdate(BaseModel):
    name: str
    email: EmailStr

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _normalize_name(value)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return _normalize_email(value)