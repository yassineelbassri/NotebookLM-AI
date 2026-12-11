
from pathlib import Path
from uuid import uuid4
import hashlib
from fastapi.responses import FileResponse
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    status
)
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.db.database import get_db
from app.db.models import Notebook, Document
from app.schemas.document import DocumentResponse
from app.services import document_service


router = APIRouter(
    prefix="/api/notebooks",
    tags=["Documents"]
)

MAX_FILE_SIZE = 50 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024


@router.post(
    "/{notebook_id}/documents",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED
)
async def upload_document(
    notebook_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    # 1. Vérifier le notebook
    notebook = db.get(Notebook, notebook_id)

    if notebook is None:
        raise HTTPException(
            status_code=404,
            detail="Notebook introuvable."
        )

    # 2. Vérifier le nom et le format
    original_name = Path(file.filename or "").name

    if not original_name:
        raise HTTPException(
            status_code=400,
            detail="Nom de fichier invalide."
        )

    if Path(original_name).suffix.lower() != ".pdf":
        raise HTTPException(
            status_code=415,
            detail="Seuls les fichiers PDF sont acceptés."
        )

    # 3. Préparer le stockage temporaire
    document_id = str(uuid4())
    storage_dir = document_service.get_document_storage(notebook_id)

    temporary_path = storage_dir / f"{document_id}.part"
    final_path = storage_dir / f"{document_id}.pdf"

    file_size = 0
    sha256 = hashlib.sha256()
    first_bytes = b""

    try:
        # 4. Écrire le fichier progressivement
        with temporary_path.open("wb") as output:
            while True:
                chunk = await file.read(CHUNK_SIZE)

                if not chunk:
                    break

                file_size += len(chunk)

                if file_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail="Le fichier dépasse la limite de 50 Mo."
                    )

                if not first_bytes:
                    first_bytes = chunk[:5]

                sha256.update(chunk)
                output.write(chunk)

        if file_size == 0 or first_bytes != b"%PDF-":
            raise HTTPException(
                status_code=400,
                detail="Le fichier fourni n'est pas un PDF valide."
            )

        file_hash = sha256.hexdigest()

        # 5. Vérifier les doublons
        duplicate = document_service.find_duplicate(
            db,
            notebook_id,
            file_hash
        )

        if duplicate is not None:
            raise HTTPException(
                status_code=409,
                detail="Ce document existe déjà dans ce notebook."
            )

        # 6. Déplacer le fichier vers son emplacement définitif
        temporary_path.replace(final_path)

        # 7. Enregistrer les métadonnées dans SQLite
        document = Document(
            id=document_id,
            notebook_id=notebook_id,
            file_name=original_name,
            file_path=str(final_path.resolve()),
            file_hash=file_hash,
            file_size=file_size,
            pages_count=0,
            status="processing"
        )

        db.add(document)
        db.commit()
        db.refresh(document)

        # 8. Indexer dans ChromaDB
        try:
            result = await run_in_threadpool(
                document_service.index_document,
                document
            )

            document.pages_count = result["pages_extracted"]
            document.status = "indexed"

            db.commit()
            db.refresh(document)

        except Exception as error:
            document_service.rollback_document(
                db,
                document_id,
                final_path
            )

            raise HTTPException(
                status_code=500,
                detail=f"Erreur pendant l'indexation : {str(error)}"
            )

        return document

    except HTTPException:
        raise

    finally:
        await file.close()

        if temporary_path.exists():
            temporary_path.unlink()


@router.get(
    "/{notebook_id}/documents",
    response_model=list[DocumentResponse]
)
def get_notebook_documents(
    notebook_id: str,
    db: Session = Depends(get_db)
):
    notebook = db.get(Notebook, notebook_id)

    if notebook is None:
        raise HTTPException(
            status_code=404,
            detail="Notebook introuvable."
        )

    return document_service.list_documents(
        db,
        notebook_id
    )


@router.get(
    "/{notebook_id}/documents/{document_id}",
    response_model=DocumentResponse
)
def get_notebook_document(
    notebook_id: str,
    document_id: str,
    db: Session = Depends(get_db)
):
    document = document_service.get_document(
        db,
        document_id
    )

    if document is None or document.notebook_id != notebook_id:
        raise HTTPException(
            status_code=404,
            detail="Document introuvable."
        )

    return document



@router.get(
    "/{notebook_id}/documents/{document_id}/file",
    response_class=FileResponse
)
def get_document_pdf(
    notebook_id: str,
    document_id: str,
    db: Session = Depends(get_db)
):
    document = document_service.get_document(
        db,
        document_id
    )

    if document is None or document.notebook_id != notebook_id:
        raise HTTPException(
            status_code=404,
            detail="Document introuvable."
        )

    if document.status != "indexed":
        raise HTTPException(
            status_code=409,
            detail="Le document n'est pas encore indexé."
        )

    pdf_path = Path(document.file_path).resolve()
    storage_dir = document_service.get_document_storage(
        notebook_id
    ).resolve()

    if not pdf_path.is_relative_to(storage_dir):
        raise HTTPException(
            status_code=403,
            detail="Accès au fichier refusé."
        )

    if not pdf_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Fichier PDF introuvable."
        )

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=document.file_name,
        content_disposition_type="inline"
    )


@router.delete(
    "/{notebook_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_notebook_document(
    notebook_id: str,
    document_id: str,
    db: Session = Depends(get_db)
):
    document = document_service.get_document(
        db,
        document_id
    )

    if document is None or document.notebook_id != notebook_id:
        raise HTTPException(
            status_code=404,
            detail="Document introuvable."
        )

    try:
        document_service.remove_document(db, document)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Impossible de supprimer complètement le document."
        )
