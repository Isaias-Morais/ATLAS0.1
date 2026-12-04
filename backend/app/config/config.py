import os
from dotenv import load_dotenv

load_dotenv()

# Integrações
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")

# Inteligência Artificial
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DEFAULT_AI_PROVIDER = os.getenv("DEFAULT_AI_PROVIDER", "gemini")
TIMEZONE = os.getenv("TIMEZONE", "America/Sao_Paulo")

# Banco de dados
DATABASE_URL = os.getenv("DATABASE_URL")
DB_ECHO = os.getenv("DB_ECHO", "False").lower() == "true"

# Segurança / Autenticação
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "10080"))

if JWT_ACCESS_TOKEN_EXPIRE_MINUTES <= 0:
    raise ValueError("JWT_ACCESS_TOKEN_EXPIRE_MINUTES deve ser maior que zero")