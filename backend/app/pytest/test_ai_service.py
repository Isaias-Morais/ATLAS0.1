import pytest

from backend.app.ai.prompt_builder import AgenteSnapshot
from backend.app.ai.providers.fake import FakeAIProvider
from backend.app.ai.providers.parser import IAResponseParser
from backend.app.services.ai_service import AIService


class FakePromptBuilder:
    """Builder controlado: instruções fixas, sem ler arquivo nem SDK externo."""

    def __init__(self, instructions: str = "Você é o ATLAS."):
        self.instructions = instructions

    def create_snapshot(self):
        return AgenteSnapshot(instructions=self.instructions, version="0" * 64)


class CapturingFakeProvider(FakeAIProvider):
    """Fake que também guarda o prompt recebido, para verificar a combinação."""

    def __init__(self):
        self.received_prompt = None

    async def generate(self, prompt: str) -> str:
        self.received_prompt = prompt
        return await super().generate(prompt)


@pytest.mark.asyncio
async def test_ai_service():
    fake = CapturingFakeProvider()
    parser = IAResponseParser()
    prompt_builder = FakePromptBuilder("Você é o ATLAS.")

    ai = AIService(provider=fake, paser=parser, prompt_builder=prompt_builder)
    resultado = await ai.generate("oi")

    # comportamento atual (inalterado)
    assert resultado.type == "conversation"
    assert resultado.message == "Olá! Como posso ajudar?"
    assert resultado.command is None

    # novo: instruções do snapshot + mensagem do usuário foram combinadas
    assert fake.received_prompt == (
        "Instruções do Atlas:\n\nVocê é o ATLAS.\n\nMensagem do usuário:\n\noi"
    )
