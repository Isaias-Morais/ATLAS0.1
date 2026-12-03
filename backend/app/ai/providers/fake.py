import json
from backend.app.ai.providers.base import BaseAIProvider
import hashlib


# IA falsa usada para testes sem gastar créditos de API real
class FakeAIProvider(BaseAIProvider):

    def __init__(self):
        # Guarda o último prompt recebido por generate() (None até a primeira chamada)
        self.last_prompt: str | None = None

    # Recebe o texto do usuário e devolve uma resposta simulada
    async def generate(self, prompt: str) -> str:
        # Registra o prompt recebido, exatamente como chegou ao provedor
        self.last_prompt = prompt

        # Se o texto vier vazio, avisa o erro
        if not prompt:
            return "Please enter a valid prompt"

        # Transforma o dicionário Python em texto JSON válido
        reponse = json.dumps({
            "type": "conversation",
            "message": "Olá! Como posso ajudar?",
            "command": None
        })

        # Devolve a resposta pronta
        return reponse