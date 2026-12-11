
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.notebook import (
    NotebookCreate,
    NotebookUpdate,
    NotebookResponse
)
from app.services import notebook_service


router = APIRouter(
    prefix="/api/notebooks",
    tags=["Notebooks"]
)


@router.post(
    "",
    response_model=NotebookResponse,
    status_code=status.HTTP_201_CREATED
)
def create_notebook(
    data: NotebookCreate,
    db: Session = Depends(get_db)
):
    notebook = notebook_service.create_notebook(db, data)

    return {
        **{
            "id": notebook.id,
            "name": notebook.name,
            "description": notebook.description,
            "created_at": notebook.created_at,
            "updated_at": notebook.updated_at
        },
        "documents_count": 0
    }


@router.get("", response_model=list[NotebookResponse])
def list_notebooks(db: Session = Depends(get_db)):
    notebooks = notebook_service.get_notebooks(db)

    return [
        {
            "id": notebook.id,
            "name": notebook.name,
            "description": notebook.description,
            "created_at": notebook.created_at,
            "updated_at": notebook.updated_at,
            "documents_count": notebook_service.count_notebook_documents(
                db, notebook.id
            )
        }
        for notebook in notebooks
    ]


@router.get("/{notebook_id}", response_model=NotebookResponse)
def get_notebook(
    notebook_id: str,
    db: Session = Depends(get_db)
):
    notebook = notebook_service.get_notebook(db, notebook_id)

    if notebook is None:
        raise HTTPException(status_code=404, detail="Notebook introuvable.")

    return {
        "id": notebook.id,
        "name": notebook.name,
        "description": notebook.description,
        "created_at": notebook.created_at,
        "updated_at": notebook.updated_at,
        "documents_count": notebook_service.count_notebook_documents(
            db, notebook.id
        )
    }


@router.patch("/{notebook_id}", response_model=NotebookResponse)
def update_notebook(
    notebook_id: str,
    data: NotebookUpdate,
    db: Session = Depends(get_db)
):
    notebook = notebook_service.get_notebook(db, notebook_id)

    if notebook is None:
        raise HTTPException(status_code=404, detail="Notebook introuvable.")

    try:
        notebook = notebook_service.update_notebook(db, notebook, data)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))

    return {
        "id": notebook.id,
        "name": notebook.name,
        "description": notebook.description,
        "created_at": notebook.created_at,
        "updated_at": notebook.updated_at,
        "documents_count": notebook_service.count_notebook_documents(
            db, notebook.id
        )
    }


@router.delete("/{notebook_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_notebook(
    notebook_id: str,
    db: Session = Depends(get_db)
):
    notebook = notebook_service.get_notebook(db, notebook_id)

    if notebook is None:
        raise HTTPException(status_code=404, detail="Notebook introuvable.")

    notebook_service.delete_notebook(db, notebook)
