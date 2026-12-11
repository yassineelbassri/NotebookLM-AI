
from time import perf_counter

from langchain_core.documents import Document
from sqlalchemy import select

from app.db.database import SessionLocal
from app.db.models import Document as DocumentModel
from app.rag.indexer import get_vector_store
from app.rag.embedding_model import get_embedding_model


def _attach_original_file_names(
    documents: list[Document],
    notebook_id: str
) -> list[Document]:
    document_ids = {
        document.metadata.get("document_id")
        for document in documents
        if document.metadata.get("document_id")
    }
    if not document_ids:
        return documents

    with SessionLocal() as db:
        rows = db.execute(
            select(DocumentModel.id, DocumentModel.file_name).where(
                DocumentModel.notebook_id == notebook_id,
                DocumentModel.id.in_(document_ids)
            )
        ).all()

    file_names = dict(rows)
    for document in documents:
        file_name = file_names.get(document.metadata.get("document_id"))
        if file_name:
            document.metadata["file_name"] = file_name

    return documents


def search_documents(
    question: str,
    notebook_id: str = "default",
    k: int = 4
):
    if not question.strip():
        raise ValueError("La question ne doit pas être vide.")

    vector_store = get_vector_store()

    results = vector_store.max_marginal_relevance_search(
        query=question,
        k=k,
        fetch_k=20,
        lambda_mult=0.5,
        filter={"notebook_id": notebook_id}
    )

    return _attach_original_file_names(results, notebook_id)


def search_documents_with_timing(
    question: str,
    notebook_id: str = "default",
    k: int = 4
) -> tuple[list, dict]:
    if not question.strip():
        raise ValueError("La question ne doit pas être vide.")

    embeddings = get_embedding_model()

    embedding_start = perf_counter()
    query_embedding = embeddings.embed_query(question)
    embedding_ms = (perf_counter() - embedding_start) * 1000

    vector_store_start = perf_counter()
    vector_store = get_vector_store()
    vector_store_init_ms = (perf_counter() - vector_store_start) * 1000

    search_start = perf_counter()
    results = vector_store.max_marginal_relevance_search_by_vector(
        embedding=query_embedding,
        k=k,
        fetch_k=20,
        lambda_mult=0.5,
        filter={"notebook_id": notebook_id}
    )
    search_ms = (perf_counter() - search_start) * 1000

    return _attach_original_file_names(results, notebook_id), {
        "embedding_ms": round(embedding_ms, 2),
        "chroma_search_ms": round(search_ms, 2),
        "vector_store_init_ms": round(vector_store_init_ms, 2)
    }
