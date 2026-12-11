from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from langchain_core.documents import Document

from app.rag.retriever import _attach_original_file_names
from app.services.document_service import index_document


def test_attach_original_file_names_replaces_internal_vector_name():
    documents = [
        Document(
            page_content="Relevant passage",
            metadata={
                "document_id": "document-123",
                "file_name": "document-123.pdf"
            }
        )
    ]
    session = MagicMock()
    session.execute.return_value.all.return_value = [
        ("document-123", "Original document.pdf")
    ]

    with patch("app.rag.retriever.SessionLocal") as session_factory:
        session_factory.return_value.__enter__.return_value = session

        result = _attach_original_file_names(documents, "notebook-123")

    assert result[0].metadata["file_name"] == "Original document.pdf"


def test_index_document_passes_original_name_to_indexer():
    document = SimpleNamespace(
        file_path="storage/document-123.pdf",
        notebook_id="notebook-123",
        id="document-123",
        file_name="Original document.pdf"
    )
    index_result = {"status": "success"}

    with patch(
        "app.services.document_service.index_pdf",
        return_value=index_result
    ) as index_pdf:
        result = index_document(document)

    index_pdf.assert_called_once_with(
        pdf_path="storage/document-123.pdf",
        notebook_id="notebook-123",
        document_id="document-123",
        display_name="Original document.pdf"
    )
    assert result == index_result
