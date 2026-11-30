from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import ValidationError

# Importações internas do projeto (dependências, banco, serviços, validações e autenticação)
from backend.app.core.dependencies import get_music_service, get_ai_service
from backend.app.database.connection import get_db
from backend.app.dispatcher.dispatcher import Dispatcher
from backend.app.interpreter.interpreter import Interpreter
from backend.app.schemas.command_scherma import CommandSchema, CommandRequest
from backend.app.security.auth import get_current_user_id
from backend.app.validators.command_validator import CommandValidator

# Cria o grupo de rotas com o prefixo "/commands" para organizar a API
router = APIRouter(
    prefix="/commands",
    tags=["Commands"]
)

# Instancia os componentes principais que vão processar o comando
validator = CommandValidator()
interpreter = Interpreter()
dispatcher = Dispatcher(music_service=get_music_service())

# Define a rota POST /commands/ que recebe e executa o comando do usuário
@router.post("/")
async def execute_command(
    text: CommandRequest,                         # Recebe o texto enviado no corpo da requisição
    db: Session = Depends(get_db),                # Injeta a sessão do banco de dados
    user_id: int = Depends(get_current_user_id)   # Pega o ID do usuário logado
):


    try:
        # 1. Tenta entender o comando usando regras locais/rápidas (sem gastar IA)
        command:CommandSchema|None = interpreter.interpret(text.text)

        # 2. Se o interpretador local não entendeu (retornou None), aciona a IA
        if command is None:
            # Inicializa o serviço de Inteligência Artificial
            ai_service = get_ai_service()
            interpretation = await ai_service.generate(text.text)

            # Se a IA achou que é só bate-papo, devolve a resposta e encerra aqui
            if interpretation.type == "conversation":
                return {
                    "tipo": "conversa",
                    "mensagem": interpretation.message
                }

            # Se a IA ficou em dúvida, pede mais detalhes ao usuário e encerra
            if interpretation.type == "clarification":
                return {
                    "tipo": "clarification",
                    "mensagem": interpretation.message
                }

            # Se a IA identificou uma ação real, extrai o comando estruturado
            if interpretation.type == "action":
                command = interpretation.command

        # 3. Valida se o comando gerado tem todos os dados corretos antes de rodar

        if command is None:
            raise ValueError("Nenhum comando válido foi identificado.")

        command = validator.validate(command)

    # Captura erros de formato/schema dos dados e retorna erro HTTP 422
    except ValidationError as e:
        raise HTTPException(
            status_code=422,
            detail=e.errors()
        )

    # Captura erros de regra de negócio/valores inválidos e retorna erro HTTP 400
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    # 4. Tudo certo: envia o comando validado para ser executado de fato
    return dispatcher.dispatch(
        command=command,
        db=db,
        user_id=user_id
    )