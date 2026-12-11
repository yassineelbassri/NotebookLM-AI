import json
from typing import Any

from langchain_core.documents import Document


def _extract_pages(metadata: dict[str, Any]) -> list[int]:
    """
    Récupère les numéros de pages depuis les métadonnées
    d'un chunk.
    """
    source_pages = metadata.get("source_pages")

    if source_pages:
        try:
            if isinstance(source_pages, str):
                pages = json.loads(source_pages)
            else:
                pages = source_pages

            if isinstance(pages, list):
                return sorted({
                    int(page)
                    for page in pages
                    if str(page).isdigit()
                })

        except (json.JSONDecodeError, TypeError, ValueError):
            pass

    # Compatibilité avec les chunks qui ne possèdent
    # pas la métadonnée source_pages.
    page_number = metadata.get("page_number")

    if page_number is not None:
        try:
            return [int(page_number)]
        except (TypeError, ValueError):
            pass

    return []


def _format_pages(pages: list[int]) -> str:
    """Formate les numéros de pages pour les citations."""
    if not pages:
        return "Page inconnue"

    if len(pages) == 1:
        return f"Page {pages[0]}"

    formatted_pages = ", ".join(str(page) for page in pages)
    return f"Pages {formatted_pages}"


def build_context(
    question: str,
    documents: list[Document],
    max_context_chars: int = 12000
) -> dict:
    """
    Construit un contexte structuré à partir des documents
    récupérés par le moteur de recherche vectorielle.

    Cette fonction ne génère aucune réponse avec un LLM.
    Elle prépare uniquement les extraits et leurs références.
    """

    if not question or not question.strip():
        raise ValueError("La question ne doit pas être vide.")

    if max_context_chars <= 0:
        raise ValueError("max_context_chars doit être supérieur à zéro.")

    context_parts = []
    sources = []

    current_length = 0
    truncated = False

    for document in documents:
        content = document.page_content.strip()

        if not content:
            continue

        metadata = document.metadata or {}

        file_name = metadata.get("file_name", "Document inconnu")
        pages = _extract_pages(metadata)

        source_id = len(sources) + 1

        source_header = (
            f"[Source {source_id}]\n"
            f"Document : {file_name}\n"
            f"{_format_pages(pages)}\n"
            f"Extrait :\n"
        )

        separator = "\n\n"
        available_chars = (
            max_context_chars
            - current_length
            - len(separator)
        )

        if available_chars <= len(source_header):
            truncated = True
            break

        available_content_chars = available_chars - len(source_header)

        if len(content) > available_content_chars:
            content = content[:available_content_chars].rstrip()
            truncated = True

        if not content:
            break

        formatted_source = source_header + content

        if context_parts:
            context_parts.append(separator)

        context_parts.append(formatted_source)
        current_length += len(formatted_source)

        if len(sources) > 0:
            current_length += len(separator)

        sources.append({
            "source_id": source_id,
            "document_id": metadata.get("document_id"),
            "file_name": file_name,
            "pages": pages,
            "page_reference": _format_pages(pages)
        })

        if truncated:
            break

    context = "".join(context_parts)

    return {
        "question": question.strip(),
        "context": context,
        "sources": sources,
        "retrieved_count": len(documents),
        "included_count": len(sources),
        "context_characters": len(context),
        "truncated": truncated
    }