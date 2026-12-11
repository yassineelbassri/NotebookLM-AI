
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, patch

from app.main import app


client = TestClient(app)


def test_chat_endpoint():

    fake_result = {
        "answer": (
            "Les quatre niveaux sont lexical, syntaxique, "
            "sémantique et pragmatique. [Source 1]"
        ),
        "sources": [
            {
                "source_id": 1,
                "file_name": "Introduction_TextMining.pdf",
                "pages": [31, 32],
                "page_reference": "Pages 31, 32"
            }
        ],
        "retrieved_count": 1,
        "included_count": 1,
        "context_characters": 184,
        "truncated": False
    }

    with patch(
        "app.api.routes.chat.ask_question",
        new_callable=AsyncMock,
        return_value=fake_result
    ) as mock_ask:

        response = client.post(
            "/api/chat",
            json={
                "question": (
                    "Quels sont les niveaux "
                    "d'analyse linguistique ?"
                ),
                "notebook_id": "test-notebook"
            }
        )

    assert response.status_code == 200

    data = response.json()

    assert data["answer"] == fake_result["answer"]
    assert data["retrieved_count"] == 1
    assert data["included_count"] == 1
    assert data["sources"][0]["pages"] == [31, 32]

    mock_ask.assert_awaited_once()

    print("\n===== TEST API CHAT =====")
    print("Status HTTP :", response.status_code)
    print("Réponse :", data["answer"])
    print("Sources :", data["sources"])
    print("Documents récupérés :", data["retrieved_count"])
    print("\nAPI CHAT : test réussi !")


if __name__ == "__main__":
    test_chat_endpoint()
