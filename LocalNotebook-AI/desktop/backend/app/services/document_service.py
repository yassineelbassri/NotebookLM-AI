
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Notebook, Document
from app.rag.indexer import index_pdf, calculate_file_hash, get_vector_store


def get_document_storage(notebook_id: str) -> Path:
    """Retourne le dossier de stockage d'un notebook."""
    directory = Path(settings.DOCUMENTS_DIR) / notebook_id
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def find_duplicate(
    db: Session,
    notebook_id: str,
    file_hash: str
) -> Document | None:
    statement = select(Document).where(
        Document.notebook_id == notebook_id,
        Document.file_hash == file_hash
    )
    return db.scalar(statement)


def list_documents(
    db: Session,
    notebook_id: str
) -> list[Document]:
    statement = (
        select(Document)
        .where(Document.notebook_id == notebook_id)
        .order_by(Document.created_at.desc())
    )
    return list(db.scalars(statement).all())


def get_document(
    db: Session,
    document_id: str
) -> Document | None:
    return db.get(Document, document_id)


def index_document(
    document: Document
) -> dict:
    """Lance l'indexation du PDF dans ChromaDB."""
    return index_pdf(
        pdf_path=document.file_path,
        notebook_id=document.notebook_id,
        document_id=document.id,
        display_name=document.file_name
    )


def delete_document_vectors(document_id: str) -> None:
    """Supprime uniquement les chunks du document concerné."""
    vector_store = get_vector_store()
    vector_store.delete(
        where={"document_id": document_id}
    )


def remove_document(
    db: Session,
    document: Document
) -> None:
    """
    Supprime les vecteurs, l'enregistrement SQLite
    et le fichier PDF.
    """
    file_path = Path(document.file_path)

    # 1. Supprimer les vecteurs ChromaDB
    delete_document_vectors(document.id)

    # 2. Supprimer l'enregistrement SQLite
    db.delete(document)
    db.commit()

    # 3. Supprimer le fichier physique
    if file_path.exists():
        file_path.unlink()


def rollback_document(
    db: Session,
    document_id: str,
    file_path: Path
) -> None:
    """Nettoie les ressources après un échec d'indexation."""
    try:
        delete_document_vectors(document_id)
    except Exception:
        pass

    document = db.get(Document, document_id)

    if document is not None:
        db.delete(document)
        db.commit()

    if file_path.exists():
        file_path.unlink()
