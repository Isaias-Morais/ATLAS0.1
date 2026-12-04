import asyncio
import logging

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from backend.app.ai.exceptions import (
    AIAuthenticationError,
    AIConfigurationError,
    AIError,
    AIInvalidResponseError,
    AIProviderUnavailableError,
    AIRateLimitError,
    AITimeoutError,
)
from backend.app.ai.providers.base import BaseAIProvider
from backend.app.config.config import (
    GEMINI_API_KEY,
    GEMINI_FALLBACK_MODELS,
    GEMINI_MODEL,
    GEMINI_TIMEOUT_SECONDS,
)

logger = logging.getLogger(__name__)


# Classe que conecta o sistema à API real do Gemini
class GeminiAIProvider(BaseAIProvider):

    # Prepara a conexão assim que a classe é criada
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        client=None,
        fallback_models: tuple[str, ...] | list[str] | None = None,
    ):
        if client is not None:
            self.client = client
        else:
            resolved_key = api_key if api_key is not None else GEMINI_API_KEY

            if not resolved_key:
                raise AIConfigurationError("GEMINI_API_KEY não configurada.")

            # Cria o cliente oficial do Google usando a chave
            self.client = genai.Client(api_key=resolved_key)

        # Define versão do modelo, fallbacks e timeout configuráveis
        self.model = model or GEMINI_MODEL
        raw_fallbacks = GEMINI_FALLBACK_MODELS if fallback_models is None else fallback_models
        self.fallback_models = tuple(
            m for m in dict.fromkeys(raw_fallbacks) if m and m != self.model
        )
        self.timeout = timeout if timeout is not None else GEMINI_TIMEOUT_SECONDS

    async def _call_model(self, model_name: str, prompt: str) -> str:
        try:
            response = await asyncio.wait_for(
                self.client.aio.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                    ),
                ),
                timeout=self.timeout,
            )
        except (asyncio.TimeoutError, TimeoutError) as e:
            logger.warning("Timeout (%ss) ao chamar Gemini (%s).", self.timeout, model_name)
            raise AITimeoutError("Tempo limite excedido ao consultar o provedor Gemini.") from e
        except genai_errors.APIError as e:
            code = getattr(e, "code", None)
            if code in (401, 403):
                logger.error("Erro de autenticação na API do Gemini (HTTP %s).", code)
                raise AIAuthenticationError(
                    "Falha de autenticação ou permissão na API do Gemini."
                ) from e
            if code == 429:
                logger.warning("Limite de requisições ou cota do Gemini excedido (HTTP 429).")
                raise AIRateLimitError(
                    "Limite de requisições ou cota da API do Gemini excedido."
                ) from e

            logger.error("Erro retornado pela API do Gemini (código %s).", code)
            raise AIProviderUnavailableError(
                "O provedor Gemini retornou um erro ao processar a solicitação."
            ) from e
        except AIError:
            raise
        except Exception as e:
            logger.error("Falha inesperada ao comunicar com o Gemini: %s", type(e).__name__)
            raise AIProviderUnavailableError(
                "Não foi possível se comunicar com o provedor Gemini."
            ) from e

        text = getattr(response, "text", None)
        if not text or not text.strip():
            raise AIInvalidResponseError("O Gemini retornou uma resposta vazia.")

        return text

    # Envia o prompt para o Gemini de forma assíncrona (com fallback automático de modelo)
    async def generate(self, prompt: str) -> str:
        candidates = (self.model, *self.fallback_models)

        for idx, model_name in enumerate(candidates):
            try:
                return await self._call_model(model_name, prompt)
            except (AITimeoutError, AIRateLimitError, AIProviderUnavailableError) as e:
                if idx + 1 >= len(candidates):
                    raise
                next_model = candidates[idx + 1]
                logger.warning(
                    "Modelo '%s' falhou (%s); tentando fallback '%s'.",
                    model_name,
                    type(e).__name__,
                    next_model,
                )