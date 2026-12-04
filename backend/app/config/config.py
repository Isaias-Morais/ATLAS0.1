import os
from dotenv import load_dotenv

load_dotenv()

# Integrações
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")

# Inteligência Artificial
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_FALLBACK_MODELS = tuple(
    model.strip()
    for model in os.getenv("GEMINI_FALLBACK_MODELS", "gemini-3.1-flash-lite").split(",")
    if model.strip()
)
GEMINI_TIMEOUT_SECONDS = float(os.getenv("GEMINI_TIMEOUT_SECONDS", "30"))
DEFAULT_AI_PROVIDER = os.getenv("DEFAULT_AI_PROVIDER", "gemini")
TIMEZONE = os.getenv("TIMEZONE", "America/Sao_Paulo")
CONVERSATION_HISTORY_LIMIT = int(os.getenv("CONVERSATION_HISTORY_LIMIT", "12"))
CONVERSATION_HISTORY_MAX_CHARS = int(os.getenv("CONVERSATION_HISTORY_MAX_CHARS", "4000"))
MEMORY_MAX_ITEMS_IN_PROMPT = int(os.getenv("MEMORY_MAX_ITEMS_IN_PROMPT", "5"))

if GEMINI_TIMEOUT_SECONDS <= 0:
    raise ValueError("GEMINI_TIMEOUT_SECONDS deve ser maior que zero")
if CONVERSATION_HISTORY_LIMIT <= 0:
    raise ValueError("CONVERSATION_HISTORY_LIMIT deve ser maior que zero")
if CONVERSATION_HISTORY_MAX_CHARS <= 0:
    raise ValueError("CONVERSATION_HISTORY_MAX_CHARS deve ser maior que zero")
if MEMORY_MAX_ITEMS_IN_PROMPT <= 0:
    raise ValueError("MEMORY_MAX_ITEMS_IN_PROMPT deve ser maior que zero")

# Banco de dados
DATABASE_URL = os.getenv("DATABASE_URL")
DB_ECHO = os.getenv("DB_ECHO", "False").lower() == "true"

# Segurança / Autenticação
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "10080"))

if JWT_ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
    raise ValueError("JWT_ACCESS_TOKEN_EXPIRE_MINUTES deve ser maior que zero")

# CORS / Origens permitidas para clientes frontend
# Para liberar novas origens (domínio de produção, PWA, apps mobile/desktop ou novas portas locais),
# defina a variável CORS_ALLOW_ORIGINS no .env com URLs separadas por vírgula (sem barra no final).
_DEFAULT_CORS_ALLOW_ORIGINS = ",".join(
    (
        "http://localhost:63343",
        "http://localhost:63344",
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
    )
)
CORS_ALLOW_ORIGINS: list[str] = [
    origin.strip()
    for origin in os.getenv("CORS_ALLOW_ORIGINS", _DEFAULT_CORS_ALLOW_ORIGINS).split(",")
    if origin.strip()
]