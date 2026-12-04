from sqlalchemy.orm import Session

from backend.app.schemas.command_scherma import CommandResponse, CommandSchema
from backend.app.schemas.reminder_schema import ReminderResponse
from backend.app.services.reminder_service import (
    create_reminder_service,
    delete_reminder_service,
    get_all_reminders_service,
    update_reminder_service,
)


class Dispatcher:

    def __init__(self, reminder_service=None, music_service=None):
        self.reminder_service = reminder_service
        self.music_service = music_service

    def dispatch(self, db: Session, command: CommandSchema, user_id: int) -> CommandResponse:
        if command is None:
            raise ValueError("Comando inválido ou não reconhecido.")

        if command.type == "lembrete":
            match command.action:
                case "criar":
                    if command.data is None:
                        raise ValueError("Faltam os dados do lembrete.")
                    created = create_reminder_service(
                        db=db,
                        user_id=user_id,
                        title=command.data.title,
                        remind_at=command.data.remind_at,
                        description=command.data.description,
                    )
                    return CommandResponse(
                        tipo="lembrete",
                        acao="criar",
                        mensagem=f"Lembrete '{created.title}' criado com sucesso.",
                        dados=ReminderResponse.model_validate(created).model_dump(mode="json"),
                    )

                case "listar":
                    reminders = get_all_reminders_service(
                        db=db,
                        user_id=user_id,
                    )
                    mensagem = (
                        "Nenhum lembrete encontrado."
                        if not reminders
                        else f"{len(reminders)} lembrete(s) encontrado(s)."
                    )
                    return CommandResponse(
                        tipo="lembrete",
                        acao="listar",
                        mensagem=mensagem,
                        dados=[
                            ReminderResponse.model_validate(r).model_dump(mode="json")
                            for r in reminders
                        ],
                    )

                case "atualizar":
                    if command.data is None:
                        raise ValueError("Faltam os dados do lembrete.")
                    updated = update_reminder_service(
                        db=db,
                        reminder_id=command.data.reminder_id,
                        user_id=user_id,
                        title=command.data.title,
                        remind_at=command.data.remind_at,
                        completed=command.data.completed,
                        description=command.data.description,
                    )
                    return CommandResponse(
                        tipo="lembrete",
                        acao="atualizar",
                        mensagem=f"Lembrete '{updated.title}' atualizado com sucesso.",
                        dados=ReminderResponse.model_validate(updated).model_dump(mode="json"),
                    )

                case "deletar":
                    if command.data is None:
                        raise ValueError("Faltam os dados do lembrete.")
                    delete_reminder_service(
                        db=db,
                        reminder_id=command.data.reminder_id,
                        user_id=user_id,
                    )
                    return CommandResponse(
                        tipo="lembrete",
                        acao="deletar",
                        mensagem="Lembrete removido com sucesso.",
                        dados={"reminder_id": command.data.reminder_id},
                    )

                case _:
                    raise ValueError(
                        f"Operação de lembrete não suportada: {command.action}."
                    )

        if command.type == "musica":
            if command.action == "tocar":
                if not command.data:
                    raise ValueError("Faltam os dados da música.")

                if not command.data.musica and not command.data.artist:
                    raise ValueError("Preciso do nome da música ou do artista.")

                if self.music_service is None:
                    raise ValueError("Serviço de música não configurado.")

                musica_id = self.music_service.tocar_musica_service(
                    musica=command.data.musica,
                    cantor=command.data.artist,
                )

                alvo = command.data.musica or command.data.artist

                return CommandResponse(
                    tipo="musica",
                    acao="tocar",
                    mensagem=f"Tocando {alvo}.",
                    dados=musica_id,
                    musica_id=musica_id,
                )

            raise ValueError(f"Operação de música não suportada: {command.action}.")

        raise ValueError(f"Tipo de comando não suportado: {command.type}.")

