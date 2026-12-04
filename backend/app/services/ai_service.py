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


DEFAULT_MAX_HISTORY_CHARS = 4000
DEFAULT_MAX_MEMORIES = 5


class AIService:
    """Orquestra a geração de resposta da IA e o tratamento do retorno."""

    def __init__(
        self,
        provider: BaseAIProvider,
        paser: IAResponseParser,
        prompt_builder: PromptBuilder,
        timezone_name: str = TIMEZONE,
        clock: Callable[[], datetime] | None = None,
        max_history_chars: int = DEFAULT_MAX_HISTORY_CHARS,
        max_memories: int = DEFAULT_MAX_MEMORIES,
    ):
        # Define o provedor de IA (ex: Gemini, OpenAI) e o formatador de resposta
        self.provider = provider
        self.paser = paser
        self.prompt_builder = prompt_builder
        self.timezone_name = timezone_name
        self.clock = clock
        self.max_history_chars = max_history_chars
        self.max_memories = max_memories

    def _format_memories(
        self,
        memories: list[dict[str, str]] | None,
    ) -> str | None:
        if not memories:
            return None

        lines: list[str] = []
        for item in memories:
            content = str(item.get("content") or "").strip()
            if not content:
                continue
            category = str(item.get("category") or "fato").strip() or "fato"
            lines.append(f"- [{category}] {content}")
            if len(lines) >= self.max_memories:
                break

        if not lines:
            return None

        return "Memórias relevantes do usuário:\n" + "\n".join(lines)

    def _format_history(
        self,
        history: list[dict[str, str]] | None,
    ) -> str | None:
        if not history:
            return None

        formatted_lines: list[str] = []
        for item in history:
            content = str(item.get("content") or "").strip()
            if not content:
                continue
            role = str(item.get("role") or "").strip().lower()
            if role == "user":
                formatted_lines.append(f"- Usuário: {content}")
            else:
                response_type = str(item.get("response_type") or "").strip()
                if response_type:
                    formatted_lines.append(f"- Atlas ({response_type}): {content}")
                else:
                    formatted_lines.append(f"- Atlas: {content}")

        if not formatted_lines:
            return None

        header = "Histórico recente da conversa:\n"
        max_chars = self.max_history_chars
        if max_chars <= len(header):
            return None

        selected_reversed: list[str] = []
        current_len = len(header)

        for line in reversed(formatted_lines):
            separator_len = 1 if selected_reversed else 0
            if current_len + separator_len + len(line) <= max_chars:
                selected_reversed.append(line)
                current_len += separator_len + len(line)
            else:
                if not selected_reversed:
                    remaining = max_chars - len(header)
                    if remaining > 3:
                        selected_reversed.append(line[: remaining - 3] + "...")
                    elif remaining > 0:
                        selected_reversed.append(line[:remaining])
                break

        if not selected_reversed:
            return None

        selected_reversed.reverse()
        return header + "\n".join(selected_reversed)

    async def generate(
        self,
        prompt: str,
        history: list[dict[str, str]] | None = None,
        memories: list[dict[str, str]] | None = None,
    ):
        # Cria um snapshot imutável das instruções do agente antes de chamar o provider
        snapshot = self.prompt_builder.create_snapshot()
        if not snapshot.instructions or not snapshot.instructions.strip():
            raise AIConfigurationError("As instruções do Atlas estão vazias.")

        agora = self.clock() if self.clock is not None else None
        contexto_temporal = build_temporal_context(
            timezone_name=self.timezone_name,
            now=agora,
        )

        # Combina instruções, contexto temporal, memórias/histórico (quando presentes) e mensagem atual
        sections = [
            f"Instruções do Atlas:\n\n{snapshot.instructions}",
            contexto_temporal,
        ]

        memories_block = self._format_memories(memories)
        if memories_block:
            sections.append(memories_block)

        history_block = self._format_history(history)
        if history_block:
            sections.append(history_block)

        sections.append(f"Mensagem do usuário:\n\n{prompt}")
        prompt_completo = "\n\n".join(sections)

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