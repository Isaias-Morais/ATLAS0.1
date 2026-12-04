import pytest

from pydantic import ValidationError
from backend.app.validators.command_validator import CommandValidator
from backend.app.schemas.command_scherma import CommandSchema, ReminderCommandData, MusicCommandData


def test_deletar_lembrete_com_id():
    validator = CommandValidator()

    command = CommandSchema(
        type="lembrete",
        action="deletar",
        data=ReminderCommandData(reminder_id=10)
    )

    resultado = validator.validate(command)

    assert resultado.data.reminder_id == 10


def test_deletar_lembrete_sem_id():
    validator = CommandValidator()

    command = CommandSchema(
        type="lembrete",
        action="deletar",
        data=ReminderCommandData()
    )

    with pytest.raises(ValidationError):
        validator.validate(command)


def test_listar_lembretes_sem_dados():
    validator = CommandValidator()

    command = CommandSchema(
        type="lembrete",
        action="listar",
        data=None
    )

    resultado = validator.validate(command)

    assert resultado is not None


def test_buscar_musica_nao_suportada():
    validator = CommandValidator()

    command = CommandSchema(
        type="musica",
        action="buscar",
        data=MusicCommandData(musica="Evidências")
    )

    with pytest.raises(ValueError, match="Operação não possui schema de validação"):
        validator.validate(command)


def test_tocar_musica():
    validator = CommandValidator()

    command = CommandSchema(
        type="musica",
        action="tocar",
        data=MusicCommandData(musica="  Evidências  ")
    )

    resultado = validator.validate(command)

    assert resultado.type == "musica"
    assert resultado.action == "tocar"
    assert isinstance(resultado.data, MusicCommandData)
    assert resultado.data.musica == "Evidências"


def test_parar_musica_nao_suportada():
    validator = CommandValidator()

    command = CommandSchema(
        type="musica",
        action="parar",
        data=MusicCommandData(musica="Evidências")
    )

    with pytest.raises(ValueError, match="Operação não possui schema de validação"):
        validator.validate(command)


def test_tocar_musica_sem_dados_levanta_validation_error():
    validator = CommandValidator()

    with pytest.raises(ValidationError):
        validator.validate(
            CommandSchema(type="musica", action="tocar", data=None)
        )

    with pytest.raises(ValidationError):
        validator.validate(
            CommandSchema(type="musica", action="tocar", data=ReminderCommandData())
        )

    with pytest.raises(ValidationError):
        MusicCommandData(musica="   ", artist="")


def test_criar_lembrete_sem_campos_obrigatorios_levanta_validation_error():
    validator = CommandValidator()

    with pytest.raises(ValidationError):
        validator.validate(
            CommandSchema(type="lembrete", action="criar", data=None)
        )

    with pytest.raises(ValidationError):
        validator.validate(
            CommandSchema(
                type="lembrete",
                action="criar",
                data=ReminderCommandData(title="Estudar"),
            )
        )

    with pytest.raises(ValidationError):
        validator.validate(
            CommandSchema(
                type="lembrete",
                action="criar",
                data=ReminderCommandData(remind_at="2026-12-04T10:00:00"),
            )
        )