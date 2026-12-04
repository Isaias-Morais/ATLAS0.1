class AIError(Exception):
    """Exceção base para falhas na camada de Inteligência Artificial."""


class AIConfigurationError(AIError):
    """Erro de configuração obrigatória para o provedor ou instruções de IA."""


class AIAuthenticationError(AIError):
    """Falha de autenticação ou permissão ao consultar o provedor de IA."""


class AIRateLimitError(AIError):
    """Limite de requisições ou cota excedido no provedor de IA."""


class AITimeoutError(AIError):
    """Tempo limite excedido ao aguardar resposta do provedor de IA."""


class AIProviderUnavailableError(AIError):
    """Erro de comunicação ou indisponibilidade do provedor de IA."""


class AIInvalidResponseError(AIError):
    """Resposta vazia, malformada ou fora do contrato esperado pela API."""
