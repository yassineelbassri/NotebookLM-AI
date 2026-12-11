
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.core.config import settings


# Dossier de stockage de la base de données
DATABASE_DIR = Path(settings.DATA_DIR)
DATABASE_DIR.mkdir(parents=True, exist_ok=True)

# Chemin de la base SQLite
DATABASE_PATH = DATABASE_DIR / "localnotebook.db"

# URL de connexion SQLite
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"

# Moteur SQLAlchemy
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
)

# Fabrique des sessions
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)


# Classe de base des modèles ORM
class Base(DeclarativeBase):
    pass


# Dépendance FastAPI pour les sessions
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
