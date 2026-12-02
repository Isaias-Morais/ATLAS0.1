from backend.app.ai.providers.fake import FakeAIProvider
from backend.app.ai.router import AIRouter


def test_ai_router():
    modelos_texto = {
        "Mistral AI": "provider_teste"
    }

    router = AIRouter(modelos_texto)
    resultado = router.select_provider("Mistral AI")

    assert resultado == "provider_teste"


def test_ai_router_seleciona_gemini():
    gemini_fake = FakeAIProvider()
    providers = {
        "gemini": gemini_fake,
    }

    router = AIRouter(providers)
    resultado = router.select_provider("gemini")

    assert resultado is gemini_fake


def test_ai_router_provedor_inexistente_retorna_none():
    providers = {
        "gemini": FakeAIProvider(),
    }

    router = AIRouter(providers)
    resultado = router.select_provider("provedor_inexistente")

    assert resultado is None
