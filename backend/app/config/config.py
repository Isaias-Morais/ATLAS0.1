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