
import hashlib
import json
from pathlib import Path

from langchain_community.document_loaders import PyMuPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_core.documents import Document

from app.core.config import settings
from app.rag.embedding_model import get_embedding_model
from app.rag.text_cleaner import clean_pdf_documents


def get_vector_store() -> Chroma:
    """Initialise ou récupère la collection ChromaDB."""

    Path(settings.CHROMA_DIR).mkdir(
        parents=True,
        exist_ok=True
    )

    return Chroma(
        collection_name="localnotebook_documents",
        persist_directory=settings.CHROMA_DIR,
        embedding_function=get_embedding_model()
    )


def calculate_file_hash(file_path: Path) -> str:
    """Calcule l'empreinte SHA-256 du fichier."""

    sha256 = hashlib.sha256()

    with file_path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(block)

    return sha256.hexdigest()



def generate_chunk_id(
    file_hash,
    notebook_id,
    document_id,
    content,
    source_pages
):
    unique_value = (
        f"{notebook_id}:{document_id}:"
        f"{file_hash}:{source_pages}:{content}"
    )

    return hashlib.sha256(
        unique_value.encode("utf-8")
    ).hexdigest()



def deduplicate_pages(
    documents: list[Document],
    file_hash: str,
    notebook_id: str
) -> list[Document]:
    """
    Regroupe les pages strictement identiques.

    Les numéros des pages originales sont conservés.
    Les pages ayant un contenu différent restent distinctes.
    """

    grouped_pages = {}

    for document in documents:

        content = document.page_content.strip()

        if not content:
            continue

        page_number = int(
            document.metadata.get("page_number", 1)
        )

        # Le contenu normalisé sert de clé de comparaison.
        content_hash = hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

        if content_hash not in grouped_pages:

            grouped_pages[content_hash] = {
                "content": content,
                "pages": [],
                "metadata": document.metadata.copy()
            }

        grouped_pages[content_hash]["pages"].append(
            page_number
        )

    unique_documents = []

    for group in grouped_pages.values():

        pages = sorted(set(group["pages"]))

        metadata = group["metadata"].copy()

        metadata["page_number"] = pages[0]
        metadata["source_pages"] = json.dumps(
            pages,
            ensure_ascii=False
        )
        metadata["file_hash"] = file_hash
        metadata["notebook_id"] = notebook_id

        unique_documents.append(
            Document(
                page_content=group["content"],
                metadata=metadata
            )
        )

    return unique_documents


def index_pdf(
    pdf_path: str,
    notebook_id: str = "default",
    document_id: str | None = None,
    display_name: str | None = None
) -> dict:
    """
    Extrait, nettoie, déduplique, découpe et indexe un PDF.
    """

    file_path = Path(pdf_path)
    source_file_name = display_name or file_path.name

    if not file_path.exists():
        raise FileNotFoundError(
            f"Document introuvable : {file_path}"
        )

    if file_path.suffix.lower() != ".pdf":
        raise ValueError(
            "Pour cette version, seul le format PDF est accepté."
        )

    if not document_id:
        document_id = calculate_file_hash(file_path)

    # 1. Identifier le fichier.
    file_hash = calculate_file_hash(file_path)

    # 2. Extraire les pages.
    loader = PyMuPDFLoader(str(file_path))
    original_documents = loader.load()

    if not original_documents:
        raise ValueError(
            "Aucun contenu extrait du PDF."
        )

    # 3. Nettoyer sans supprimer les répétitions.
    cleaned_documents = clean_pdf_documents(
        original_documents
    )

    if not cleaned_documents:
        raise ValueError(
            "Aucun contenu exploitable après nettoyage."
        )

    # 4. Ajouter les métadonnées.
    for document in cleaned_documents:

        page = document.metadata.get("page", 0)

        document.metadata["page_number"] = int(page) + 1
        document.metadata["file_name"] = source_file_name
        document.metadata["file_hash"] = file_hash
        document.metadata["notebook_id"] = notebook_id
        document.metadata["document_id"] = document_id

    # 5. Regrouper uniquement les pages identiques.
    unique_pages = deduplicate_pages(
        documents=cleaned_documents,
        file_hash=file_hash,
        notebook_id=notebook_id
    )
    document_id=document_id
    # 6. Découper les pages uniques.
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=700,
        chunk_overlap=100,
        separators=[
            "\n\n",
            "\n",
            ". ",
            " ",
            ""
        ]
    )

    chunks = splitter.split_documents(unique_pages)

    if not chunks:
        raise ValueError(
            "Aucun chunk généré."
        )

    # 7. Générer des identifiants stables.
    
    chunk_ids = []

    for chunk in chunks:
        chunk_ids.append(generate_chunk_id(
            file_hash=file_hash,
            notebook_id=notebook_id,
            document_id=document_id,
            content=chunk.page_content,
            source_pages=chunk.metadata["source_pages"]
        ))


    # 8. Récupérer ChromaDB.
    vector_store = get_vector_store()

    if not isinstance(document_id, str):
        raise TypeError(
            f"document_id doit être une chaîne, reçu : {type(document_id).__name__} "
            f"({document_id!r})"
        )
    # 9. Supprimer l'ancienne version de ce document
    # uniquement dans le notebook concerné.
    vector_store.delete(
        where={
            "document_id": document_id
        }
    )

    # 10. Indexer les nouveaux chunks.
    vector_store.add_documents(
        documents=chunks,
        ids=chunk_ids
    )

    return {
        "file_name": source_file_name,
        "file_hash": file_hash,
        "pages_extracted": len(original_documents),
        "pages_cleaned": len(cleaned_documents),
        "unique_pages": len(unique_pages),
        "duplicate_pages_grouped": (
            len(cleaned_documents) - len(unique_pages)
        ),
        "chunks_indexed": len(chunks),
        "notebook_id": notebook_id,
        "vector_store": "ChromaDB",
        "status": "success"
    }
