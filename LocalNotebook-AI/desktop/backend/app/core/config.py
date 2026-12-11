
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = Path(__file__).resolve().parents[4]


class Settings(BaseSettings):
    APP_NAME: str = "LocalNotebook AI"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True
    OFFLINE_MODE: bool = True

    # Stockage du backend
    DATA_DIR: str = str(BACKEND_DIR / "data")
    DOCUMENTS_DIR: str = str(BACKEND_DIR / "data" / "documents")
    CHROMA_DIR: str = str(BACKEND_DIR / "data" / "chroma")
    
    LLM_BASE_URL: str = "http://127.0.0.1:8080/v1"
    LLM_MODEL: str = "local-qwen3"

    # Modèle d'embeddings
    EMBEDDING_MODEL: str = "intfloat/multilingual-e5-small"
    EMBEDDING_DEVICE: str = "cpu"
    MODEL_CACHE_DIR: str = str(
        PROJECT_ROOT / "models" / "embeddings" / "cache"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()
