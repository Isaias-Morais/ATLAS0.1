from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session
from pydantic import ValidationError

# Importações internas do projeto (dependências, banco, serviços, validações e autenticação)
from backend.app.ai.exceptions import (
    AIAuthenticationError,
    AIConfigurationError,
    AIError,
    AIInvalidResponseError,
    AIProviderUnavailableError,
    AIRateLimitError,
    AITimeoutError,
)
from backend.app.core.dependencies import get_music_service, get_ai_service
from backend.app.database.connection import get_db
from backend.app.dispatcher.dispatcher import Dispatcher
from backend.app.interpreter.interpreter import Interpreter
from backend.app.schemas.command_scherma import CommandRequest, CommandResponse, CommandSchema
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
@router.post("/", response_model=CommandResponse)
async def execute_command(
    text: CommandRequest,                         # Recebe o texto enviado no corpo da requisição
    db: Session = Depends(get_db),                # Injeta a sessão do banco de dados
    user_id: int = Depends(get_current_user_id)   # Pega o ID do usuário logado
):
    if not text.text or not text.text.strip():
        raise HTTPException(
            status_code=400,
            detail="O comando não pode estar vazio."
        )

    try:
        # 1. Tenta entender o comando usando regras locais/rápidas (sem gastar IA)
        command: CommandSchema | None = interpreter.interpret(text.text)

        # 2. Se o interpretador local não entendeu (retornou None), aciona a IA
        if command is None:
            # Inicializa o serviço de Inteligência Artificial
            ai_service = get_ai_service()
            interpretation = await ai_service.generate(text.text)

            # Se a IA achou que é só bate-papo, devolve a resposta e encerra aqui
            if interpretation.type == "conversation":
                return CommandResponse(
                    tipo="conversa",
                    acao=None,
                    mensagem=interpretation.message,
                    dados=None,
                )

            # Se a IA ficou em dúvida, pede mais detalhes ao usuário e encerra
            if interpretation.type == "clarification":
                return CommandResponse(
                    tipo="clarification",
                    acao=None,
                    mensagem=interpretation.message,
                    dados=None,
                )

            # Se a IA identificou uma ação real, extrai o comando estruturado
            if interpretation.type == "action":
                command = interpretation.command
            else:
                raise AIInvalidResponseError("Tipo de interpretação inválido.")

        # 3. Valida se o comando gerado tem todos os dados corretos antes de rodar
        if command is None:
            raise ValueError("Nenhum comando válido foi identificado.")

        command = validator.validate(command)

        # 4. Tudo certo: envia o comando validado para ser executado de fato
        return dispatcher.dispatch(
            command=command,
            db=db,
            user_id=user_id,
        )

    # Preserva HTTPException explícitas lançadas pelos serviços (ex.: 404/403/401)
    except HTTPException:
        raise

    # Captura erros de formato/schema dos dados e retorna erro HTTP 422
    except ValidationError as e:
        raise HTTPException(
            status_code=422,
            detail=jsonable_encoder(e.errors())
        )

    # Captura falhas da camada de IA com mapeamento HTTP apropriado
    except AITimeoutError as e:
        raise HTTPException(
            status_code=504,
            detail=str(e)
        )

    except AIRateLimitError as e:
        raise HTTPException(
            status_code=429,
            detail=str(e)
        )

    except AIInvalidResponseError as e:
        raise HTTPException(
            status_code=502,
            detail=str(e)
        )

    except (
        AIConfigurationError,
        AIAuthenticationError,
        AIProviderUnavailableError,
        AIError,
    ) as e:
        raise HTTPException(
            status_code=503,
            detail=str(e)
        )

    # Captura erros de regra de negócio/valores inválidos e retorna erro HTTP 400
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )