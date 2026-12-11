from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from app.api.routes import health, chat, notebooks
from app.core.config import settings
from app.api.routes import health, chat
from app.api.routes import health, chat, notebooks, documents
from app.db.init_db import init_database

init_database()

app = FastAPI(
    title=settings.APP_NAME,
    description="Local-first AI assistant based on RAG and local LLMs",
    version=settings.APP_VERSION
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:4200",
        "http://127.0.0.1:4200",
        "http://localhost:4000",
        "http://127.0.0.1:4000",
        "http://10.0.2.2:8000"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

app.include_router(notebooks.router)

app.include_router(documents.router)

# Enregistrement des routes
app.include_router(
    health.router,
    prefix="/api",
    tags=["Health"]
)

app.include_router(
    chat.router
)


@app.get("/")
async def root():
    return {
        "application": settings.APP_NAME,
        "status": "running",
        "documentation": "/docs"
    }
