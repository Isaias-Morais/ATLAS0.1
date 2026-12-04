import re

REDACTED_PLACEHOLDER = "[CONTEUDO_SENSIVEL_OMITIDO]"

_SECRET_PATTERNS = (
    # JWT (header.payload.signature)
    re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+"),
    # Tokens Bearer
    re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{8,}", re.IGNORECASE),
    # Chaves Google / Gemini
    re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
    # Chaves estilo OpenAI / sk-
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    # URLs com credenciais embutidas (://user:pass@)
    re.compile(r"(?<=://)[^\s:/@]+:[^\s/@]+(?=@)"),
    # Declarações explícitas de segredos em texto livre ou estilo env/key=value
    re.compile(
        r"\b(?:minha\s+senha|meu\s+token|minha\s+chave|senha|password|secret|api[_\s]?key)\s*(?:é|eh|e|=|:)\s*(?!\[CONTEUDO_SENSIVEL_OMITIDO\])[^\s,;]+",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:JWT_SECRET_KEY|GEMINI_API_KEY|YOUTUBE_API_KEY|DATABASE_URL)\s*=\s*(?!\[CONTEUDO_SENSIVEL_OMITIDO\])[^\s,;]+",
        re.IGNORECASE,
    ),
)


def contains_sensitive_secret(text: str) -> bool:
    """Retorna True se o texto contiver indícios de tokens, chaves ou credenciais."""
    if not text:
        return False
    return any(pattern.search(text) is not None for pattern in _SECRET_PATTERNS)


def sanitize_for_history(text: str) -> str:
    """Substitui trechos sensíveis detectados antes de gravar no histórico de conversa."""
    if not text:
        return text

    sanitized = text
    for pattern in _SECRET_PATTERNS:
        sanitized = pattern.sub(REDACTED_PLACEHOLDER, sanitized)
    return sanitized
