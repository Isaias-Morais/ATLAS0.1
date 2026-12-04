import inspect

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
from backend.app.services.conversation_service import (
    get_or_create_conversation,
    get_recent_history_for_ai,
    record_turn,
)
from backend.app.services.memory_service import (
    extract_and_store_from_message,
    retrieve_relevant_memories,
)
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


async def _invoke_ai_service(
    ai_service,
    prompt: str,
    history: list[dict[str, str]],
    memories: list[dict[str, str]],
):
    sig = inspect.signature(ai_service.generate)
    kwargs = {}
    if "history" in sig.parameters:
        kwargs["history"] = history
    if "memories" in sig.parameters:
        kwargs["memories"] = memories
    return await ai_service.generate(prompt, **kwargs)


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
        conversation = None
        persist_turn = False
        history: list[dict[str, str]] = []
        memories: list[dict[str, str]] = []

        if db is not None:
            conversation = get_or_create_conversation(
                db=db,
                user_id=user_id,
                conversation_id=text.conversation_id,
                title_hint=text.text,
                private_mode=not text.save_memory,
            )
            persist_turn = text.save_memory and not conversation.private_mode
            if persist_turn:
                history = get_recent_history_for_ai(
                    db=db,
                    conversation_id=conversation.id,
                    user_id=user_id,
                )
                memories = retrieve_relevant_memories(
                    db=db,
                    user_id=user_id,
                    query_text=text.text,
                )

        # 1. Tenta entender o comando usando regras locais/rápidas (sem gastar IA)
        command: CommandSchema | None = interpreter.interpret(text.text)
        response: CommandResponse | None = None

        # 2. Se o interpretador local não entendeu (retornou None), aciona a IA
        if command is None:
            # Inicializa o serviço de Inteligência Artificial
            ai_service = get_ai_service()
            interpretation = await _invoke_ai_service(
                ai_service,
                text.text,
                history,
                memories,
            )

            # Se a IA achou que é só bate-papo, devolve a resposta e encerra aqui
            if interpretation.type == "conversation":
                response = CommandResponse(
                    tipo="conversa",
                    acao=None,
                    mensagem=interpretation.message,
                    dados=None,
                )

            # Se a IA ficou em dúvida, pede mais detalhes ao usuário e encerra
            elif interpretation.type == "clarification":
                response = CommandResponse(
                    tipo="clarification",
                    acao=None,
                    mensagem=interpretation.message,
                    dados=None,
                )

            # Se a IA identificou uma ação real, extrai o comando estruturado
            elif interpretation.type == "action":
                command = interpretation.command
            else:
                raise AIInvalidResponseError("Tipo de interpretação inválido.")

        if response is None:
            # 3. Valida se o comando gerado tem todos os dados corretos antes de rodar
            if command is None:
                raise ValueError("Nenhum comando válido foi identificado.")

            command = validator.validate(command)

            # 4. Tudo certo: envia o comando validado para ser executado de fato
            response = dispatcher.dispatch(
                command=command,
                db=db,
                user_id=user_id,
            )

        if conversation is not None:
            response.conversation_id = conversation.id
            if persist_turn:
                record_turn(
                    db=db,
                    conversation=conversation,
                    user_id=user_id,
                    user_text=text.text,
                    assistant_text=response.mensagem,
                    response_type=response.tipo,
                    action_name=response.acao,
                )
                extract_and_store_from_message(
                    db=db,
                    user_id=user_id,
                    text=text.text,
                    conversation_id=conversation.id,
                )
        else:
            response.conversation_id = text.conversation_id

        return response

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