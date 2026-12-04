import json
import logging
from collections.abc import Callable
from datetime import datetime

from pydantic import ValidationError

from backend.app.ai.exceptions import AIConfigurationError, AIInvalidResponseError
from backend.app.ai.prompt_builder import PromptBuilder
from backend.app.ai.providers.base import BaseAIProvider
from backend.app.ai.providers.parser import IAResponseParser
from backend.app.ai.temporal_context import build_temporal_context
from backend.app.config.config import TIMEZONE

logger = logging.getLogger(__name__)


class AIService:
    """Orquestra a geração de resposta da IA e o tratamento do retorno."""

    def __init__(
        self,
        provider: BaseAIProvider,
        paser: IAResponseParser,
        prompt_builder: PromptBuilder,
        timezone_name: str = TIMEZONE,
        clock: Callable[[], datetime] | None = None,
    ):
        # Define o provedor de IA (ex: Gemini, OpenAI) e o formatador de resposta
        self.provider = provider
        self.paser = paser
        self.prompt_builder = prompt_builder
        self.timezone_name = timezone_name
        self.clock = clock

    async def generate(self, prompt: str):
        # Cria um snapshot imutável das instruções do agente antes de chamar o provider
        snapshot = self.prompt_builder.create_snapshot()
        if not snapshot.instructions or not snapshot.instructions.strip():
            raise AIConfigurationError("As instruções do Atlas estão vazias.")

        agora = self.clock() if self.clock is not None else None
        contexto_temporal = build_temporal_context(
            timezone_name=self.timezone_name,
            now=agora,
        )

        # Combina as instruções completas do snapshot, contexto temporal e mensagem do usuário
        prompt_completo = (
            f"Instruções do Atlas:\n\n{snapshot.instructions}\n\n"
            f"{contexto_temporal}\n\n"
            f"Mensagem do usuário:\n\n{prompt}"
        )

        # Envia o prompt completo para a IA e aguarda a resposta em texto puro
        resposta_bruta = await self.provider.generate(prompt_completo)

        # Converte/interpreta a resposta bruta para o formato esperado pelo sistema
        try:
            return self.paser.parse(resposta_bruta)
        except (json.JSONDecodeError, ValidationError) as e:
            logger.warning("Resposta inválida recebida do provedor de IA: %s", type(e).__name__)
            raise AIInvalidResponseError(
                "A IA retornou uma resposta em formato inválido."
            ) from e