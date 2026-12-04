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

if GEMINI_TIMEOUT_SECONDS <= 0:
    raise ValueError("GEMINI_TIMEOUT_SECONDS deve ser maior que zero")

# Banco de dados
DATABASE_URL = os.getenv("DATABASE_URL")
DB_ECHO = os.getenv("DB_ECHO", "False").lower() == "true"

# Segurança / Autenticação
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "10080"))

if JWT_ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
    raise ValueError("JWT_ACCESS_TOKEN_EXPIRE_MINUTES deve ser maior que zero")