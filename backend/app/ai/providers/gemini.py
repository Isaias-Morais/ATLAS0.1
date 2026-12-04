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
    ):
        if client is not None:
            self.client = client
        else:
            resolved_key = api_key if api_key is not None else GEMINI_API_KEY

            if not resolved_key:
                raise AIConfigurationError("GEMINI_API_KEY não configurada.")

            # Cria o cliente oficial do Google usando a chave
            self.client = genai.Client(api_key=resolved_key)

        # Define versão do modelo e timeout configuráveis
        self.model = model or GEMINI_MODEL
        self.timeout = timeout if timeout is not None else GEMINI_TIMEOUT_SECONDS

    # Envia o prompt para o Gemini de forma assíncrona e devolve o texto
    async def generate(self, prompt: str) -> str:
        try:
            response = await asyncio.wait_for(
                self.client.aio.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                    ),
                ),
                timeout=self.timeout,
            )
        except (asyncio.TimeoutError, TimeoutError) as e:
            logger.warning("Timeout (%ss) ao chamar Gemini (%s).", self.timeout, self.model)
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