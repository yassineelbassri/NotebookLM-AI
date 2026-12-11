
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from pathlib import Path
import shutil

from app.db.models import Notebook, Document
from app.schemas.notebook import NotebookCreate, NotebookUpdate
from app.core.config import settings
from app.rag.indexer import get_vector_store


def create_notebook(db: Session, data: NotebookCreate) -> Notebook:
    notebook = Notebook(
        name=data.name.strip(),
        description=data.description
    )

    db.add(notebook)
    db.commit()
    db.refresh(notebook)

    return notebook


def get_notebooks(db: Session) -> list[Notebook]:
    statement = select(Notebook).order_by(Notebook.created_at.desc())
    return list(db.scalars(statement).all())


def get_notebook(db: Session, notebook_id: str) -> Notebook | None:
    return db.get(Notebook, notebook_id)


def update_notebook(
    db: Session,
    notebook: Notebook,
    data: NotebookUpdate
) -> Notebook:

    updates = data.model_dump(exclude_unset=True)

    for field, value in updates.items():
        if field == "name" and value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Le nom du notebook ne peut pas être vide.")

        setattr(notebook, field, value)

    db.commit()
    db.refresh(notebook)

    return notebook


def delete_notebook(db: Session, notebook: Notebook) -> None:
    documents = list(notebook.documents)

    try:
        vector_store = get_vector_store()
        for document in documents:
            vector_store.delete(where={"document_id": document.id})
    except Exception:
        db.rollback()
        raise

    db.delete(notebook)
    db.commit()

    storage_directory = Path(settings.DOCUMENTS_DIR) / notebook.id
    if storage_directory.exists():
        shutil.rmtree(storage_directory)


def count_notebook_documents(db: Session, notebook_id: str) -> int:
    statement = (
        select(func.count(Document.id))
        .where(Document.notebook_id == notebook_id)
    )
    return db.scalar(statement) or 0
