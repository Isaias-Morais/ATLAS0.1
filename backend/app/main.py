from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from backend.app.config.config import CORS_ALLOW_ORIGINS
from backend.app.database.base import Base
from backend.app.database.connection import engine
from backend.app.models.user import User
from backend.app.models.reminder import Reminder
from backend.app.models.conversation import Conversation, ConversationMessage
from backend.app.models.memory import UserMemory
from backend.app.routes.user_routes import router as user_router
from backend.app.routes.reminder_routes import router as reminder_router
from backend.app.routes.auth_routes import router as auth_router
from backend.app.routes.command_routes import router as command_router
from backend.app.routes.conversation_routes import router as conversation_router
from backend.app.routes.memory_routes import router as memory_router

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"

app = FastAPI()

# Middlewares globais da aplicação (ex.: CORS, futuros middlewares de logging/rate limiting).
# Para alterar origens permitidas sem editar código, configure CORS_ALLOW_ORIGINS em .env / config.py.
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Inicialização do banco no startup atual (ATLAS0.1).
# Evolução planejada: migrar para lifespan do FastAPI e substituir create_all por migrações versionadas (Alembic).
@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)


# Registro dos routers da API: adicione aqui novos módulos de rotas (ex.: futuros recursos de agenda/notificações).
app.include_router(user_router)
app.include_router(reminder_router)
app.include_router(auth_router)
app.include_router(command_router)
app.include_router(conversation_router)
app.include_router(memory_router)


@app.get("/")
def root():
    return {"message": "ATLAS ONLINE"}


def mount_frontend(target_app: FastAPI) -> None:
    """Serve o frontend estático em /app no mesmo servidor da API.

    Permite expor frontend e backend em um único túnel HTTPS (ex.: cloudflared) sem depender de CORS
    entre origens distintas, preservando a rota raiz GET / da API.
    """
    if not FRONTEND_DIR.is_dir():
        return

    @target_app.get("/app", include_in_schema=False)
    def redirect_frontend_root():
        # Redirecionamento relativo preserva o esquema HTTPS atrás de túneis/proxies
        # e garante resolução correta de ./js/, ./css/ e ./login.html sob /app/.
        return RedirectResponse(url="/app/", status_code=307)

    target_app.mount(
        "/app",
        StaticFiles(directory=str(FRONTEND_DIR), html=True),
        name="frontend",
    )


mount_frontend(app)
