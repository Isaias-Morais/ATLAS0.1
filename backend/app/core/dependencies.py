# Importações dos componentes de Inteligência Artificial (prompts, provedor Gemini e interpretador de resposta)
from backend.app.ai.prompt_builder import PromptBuilder
from backend.app.ai.providers.gemini import GeminiAIProvider
from backend.app.ai.providers.parser import IAResponseParser

# Importações de configuração, integração com YouTube e regras de negócio (services)
from backend.app.config.config import YOUTUBE_API_KEY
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
    ai_provider = GeminiAIProvider()                                 # Configura o modelo do Gemini
    ai_response = IAResponseParser()                                 # Configura o parser para tratar as respostas da IA
    prompt_builder = PromptBuilder("AGENT.md", "CONTRATO_IA.md")     # Carrega os arquivos base de instruções/regras da IA

    # Monta o serviço principal unindo o provedor, o parser e o construtor de prompts
    # Obs: há um pequeno erro de digitação no parâmetro 'paser' (deveria ser 'parser' se não estiver assim na classe AIService)
    ai_service = AIService(
        provider=ai_provider,
        paser=ai_response,
        prompt_builder=prompt_builder
    )

    return ai_service