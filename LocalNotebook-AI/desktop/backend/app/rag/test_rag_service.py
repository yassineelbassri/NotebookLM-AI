
import asyncio
import pytest

from unittest.mock import patch, AsyncMock

from langchain_core.documents import Document

from app.rag.rag_service import ask_question


@pytest.mark.asyncio
async def test_rag_service():

    fake_documents = [
        Document(
            page_content=(
                "Le Text Mining comporte quatre niveaux "
                "d'analyse linguistique : lexical, "
                "syntaxique, sémantique et pragmatique."
            ),
            metadata={
                "file_name": "Introduction_TextMining.pdf",
                "page_number": 31,
                "source_pages": "[31, 32]",
                "notebook_id": "test-notebook"
            }
        )
    ]

    fake_answer = (
        "Les quatre niveaux d'analyse linguistique sont "
        "lexical, syntaxique, sémantique et pragmatique. "
        "[Source 1]"
    )

    with patch(
        "app.rag.rag_service.search_documents",
        return_value=fake_documents
    ) as mock_search:

        with patch(
            "app.rag.rag_service.LocalLLMClient"
        ) as mock_llm_class:

            mock_llm = mock_llm_class.return_value

            mock_llm.generate = AsyncMock(
                return_value=fake_answer
            )

            result = await ask_question(
                question=(
                    "Quels sont les niveaux "
                    "d'analyse linguistique ?"
                ),
                notebook_id="test-notebook"
            )

            # Vérifications
            assert result["answer"] == fake_answer
            assert result["retrieved_count"] == 1
            assert result["included_count"] == 1
            assert len(result["sources"]) == 1

            mock_search.assert_called_once()

            mock_llm.generate.assert_awaited_once()

            print("\n===== TEST RAG SERVICE =====")
            print("Question : Quels sont les niveaux d'analyse linguistique ?")
            print("\nRéponse :", result["answer"])
            print("\nSources :", result["sources"])
            print("\nDocuments récupérés :", result["retrieved_count"])
            print("Documents intégrés :", result["included_count"])
            print("Caractères du contexte :", result["context_characters"])
            print("\nRAG Service : test réussi !")


if __name__ == "__main__":
    asyncio.run(test_rag_service())
