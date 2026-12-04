from backend.app.schemas.command_scherma import (
    CommandSchema,
    CreateReminderData,
    DeleteReminderData,
    ListReminderData,
    MusicCommandData,
    ReminderCommandData,
    UpdateReminderData,
)


class CommandValidator:

    def __init__(self):
        self.schemas = {
            ("lembrete", "criar"): CreateReminderData,
            ("lembrete", "deletar"): DeleteReminderData,
            ("lembrete", "atualizar"): UpdateReminderData,
            ("lembrete", "listar"): ListReminderData,
            ("musica", "tocar"): MusicCommandData,
        }

    def validate(self, command: CommandSchema) -> CommandSchema:
        if command is None:
            raise ValueError("Operação não possui schema de validação.")

        key = (command.type, command.action)
        schema = self.schemas.get(key)

        if schema is None:
            raise ValueError("Operação não possui schema de validação.")

        if command.data is None:
            data = {}
        elif isinstance(command.data, dict):
            data = {k: v for k, v in command.data.items() if v is not None}
        else:
            data = command.data.model_dump(exclude_none=True)

        validated_data = schema.model_validate(data)

        if command.type == "musica":
            typed_data = validated_data
        elif isinstance(validated_data, ListReminderData):
            typed_data = None
        else:
            typed_data = ReminderCommandData.model_validate(
                validated_data.model_dump(exclude_none=True)
            )

        return CommandSchema(
            type=command.type,
            action=command.action,
            data=typed_data,
        )

