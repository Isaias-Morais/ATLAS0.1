# Importações dos componentes de Inteligência Artificial (prompts, provedor Gemini, roteador e interpretador de resposta)
from backend.app.ai.prompt_builder import PromptBuilder
from backend.app.ai.providers.gemini import GeminiAIProvider
from backend.app.ai.providers.parser import IAResponseParser
from backend.app.ai.router import AIRouter

# Importações de configuração, integração com YouTube e regras de negócio (services)
from backend.app.config.config import YOUTUBE_API_KEY, DEFAULT_AI_PROVIDER
from backend.app.providers.youtube_provider import YouTubeProvider
from backend.app.services.ai_service import AIService
from backend.app.services.music_service import MusicService


def get_music_service():
    """Cria e retorna o serviço de música já conectado à API do YouTube."""
    provider = YouTubeProvider(YOUTUBE_API_KEY)  # Inicializa o cliente do YouTube com a chave de API
    music = MusicService(provider)               # Injeta o provedor dentro do serviço de música
    return music


def get_ai_service():
    """Cria e retorna o serviço de IA com suas dependências configuradas."""
    gemini_provider = GeminiAIProvider()
    providers = {
        "gemini": gemini_provider,
    }
    router = AIRouter(providers)
    selected_provider = router.select_provider(DEFAULT_AI_PROVIDER)

    if selected_provider is None:
        raise ValueError(f"Provedor de IA '{DEFAULT_AI_PROVIDER}' não encontrado.")

    ai_response = IAResponseParser()                                 # Configura o parser para tratar as respostas da IA
    prompt_builder = PromptBuilder("AGENT.md", "CONTRATO_IA.md")     # Carrega os arquivos base de instruções/regras da IA

    # Monta o serviço principal unindo o provedor selecionado, o parser e o construtor de prompts
    ai_service = AIService(
        provider=selected_provider,
        paser=ai_response,
        prompt_builder=prompt_builder,
    )

    return ai_service