from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_unknown_notebook_tool_returns_not_found():
    response = client.post(
        "/api/notebooks/test-notebook/tools/unknown",
        json={}
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Outil inconnu."


def test_chat_history_requires_existing_notebook():
    response = client.get(
        "/api/notebooks/test-notebook-does-not-exist/chat/history"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Notebook introuvable."
