from backend.app.ai.prompt_builder import PromptBuilder
from backend.app.ai.providers.gemini import GeminiAIProvider
from backend.app.ai.providers.parser import IAResponseParser
from backend.app.config.config import YOUTUBE_API_KEY
from backend.app.providers.youtube_provider import YouTubeProvider
from backend.app.services.ai_service import AIService

from backend.app.services.music_service import MusicService

def get_music_service():
    provider = YouTubeProvider(YOUTUBE_API_KEY)

    music = MusicService(provider)

    return music

def get_ai_service():
    ai_provider = GeminiAIProvider()
    ai_response = IAResponseParser()
    prompt_builder = PromptBuilder("AGENT.md")

    ai_service = AIService(
        provider=ai_provider,
        paser=ai_response,
        prompt_builder=prompt_builder
    )

    return ai_service