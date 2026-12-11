import json
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.routes import chat as chat_routes
from app.db import init_db
from app.db.database import Base, get_db
from app.db.models import ChatMessage, Notebook, NotebookConversation
from app.main import app


@pytest.fixture
def conversation_client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    test_sessions = sessionmaker(bind=engine, autoflush=False)
    with test_sessions() as db:
        notebook = Notebook(name="Conversation test")
        db.add(notebook)
        db.commit()
        db.refresh(notebook)
        notebook_id = notebook.id

    def override_get_db():
        with test_sessions() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(chat_routes, "SessionLocal", test_sessions)
    with TestClient(app) as client:
        yield client, notebook_id, test_sessions
    app.dependency_overrides.pop(get_db, None)
    engine.dispose()


def test_conversations_keep_messages_and_tool_results_isolated(
    conversation_client
):
    client, notebook_id, test_sessions = conversation_client
    first = client.post(
        f"/api/notebooks/{notebook_id}/conversations",
        json={}
    )
    second = client.post(
        f"/api/notebooks/{notebook_id}/conversations",
        json={}
    )

    assert first.status_code == 201
    assert second.status_code == 201
    first_id = first.json()["id"]
    second_id = second.json()["id"]

    chat_routes.persist_chat_exchange(
        notebook_id=notebook_id,
        conversation_id=first_id,
        question="  Comment fonctionne   le RAG ? ",
        answer="Il recherche des passages pertinents.",
        sources=[{"file_name": "cours.pdf", "pages": [2]}]
    )
    chat_routes.persist_tool_exchange(
        notebook_id=notebook_id,
        conversation_id=second_id,
        tool="summary",
        answer="Résumé du document.",
        sources=[]
    )

    first_messages = client.get(
        f"/api/notebooks/{notebook_id}/conversations/{first_id}/messages"
    )
    second_messages = client.get(
        f"/api/notebooks/{notebook_id}/conversations/{second_id}/messages"
    )
    conversations = client.get(
        f"/api/notebooks/{notebook_id}/conversations"
    ).json()

    assert [message["role"] for message in first_messages.json()] == [
        "user",
        "assistant"
    ]
    assert [message["content"] for message in first_messages.json()] == [
        "  Comment fonctionne   le RAG ? ",
        "Il recherche des passages pertinents."
    ]
    assert [message["message_type"] for message in second_messages.json()] == [
        "tool_request",
        "tool_result"
    ]
    assert second_messages.json()[1]["tool_name"] == "summary"
    assert json.loads(second_messages.json()[1]["sources_json"]) == []
    assert {item["id"] for item in conversations} == {first_id, second_id}
    assert next(item for item in conversations if item["id"] == first_id)[
        "title"
    ] == "Comment fonctionne le RAG ?"
    assert next(item for item in conversations if item["id"] == second_id)[
        "title"
    ] == "Résumé"

    renamed = client.patch(
        f"/api/notebooks/{notebook_id}/conversations/{first_id}",
        json={"title": "Questions RAG"}
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Questions RAG"

    deleted = client.delete(
        f"/api/notebooks/{notebook_id}/conversations/{first_id}"
    )
    assert deleted.status_code == 204
    assert client.get(
        f"/api/notebooks/{notebook_id}/conversations/{first_id}/messages"
    ).status_code == 404
    assert client.get(
        f"/api/notebooks/{notebook_id}/conversations/{second_id}/messages"
    ).json()[1]["content"] == "Résumé du document."

    with test_sessions() as db:
        assert db.query(ChatMessage).filter_by(
            conversation_id=first_id
        ).count() == 0
        assert db.get(NotebookConversation, second_id) is not None


def test_existing_chat_messages_are_migrated_to_a_conversation(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE notebooks ("
            "id VARCHAR(36) PRIMARY KEY, "
            "name VARCHAR(150) NOT NULL, "
            "description TEXT, "
            "created_at DATETIME NOT NULL, "
            "updated_at DATETIME NOT NULL)"
        ))
        connection.execute(text(
            "CREATE TABLE chat_messages ("
            "id VARCHAR(36) PRIMARY KEY, "
            "notebook_id VARCHAR(36) NOT NULL, "
            "role VARCHAR(20) NOT NULL, "
            "content TEXT NOT NULL, "
            "sources_json TEXT, "
            "created_at DATETIME NOT NULL)"
        ))
        connection.execute(text(
            "INSERT INTO notebooks "
            "(id, name, created_at, updated_at) "
            "VALUES ('legacy-book', 'Ancien notebook', "
            "'2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        ))
        connection.execute(text(
            "INSERT INTO chat_messages "
            "(id, notebook_id, role, content, created_at) "
            "VALUES ('legacy-message', 'legacy-book', 'user', "
            "'Question conservée', '2026-01-01 00:00:00')"
        ))

    monkeypatch.setattr(init_db, "engine", engine)
    init_db.init_database()

    with Session(engine) as db:
        conversation = db.query(NotebookConversation).filter_by(
            notebook_id="legacy-book"
        ).one()
        message = db.get(ChatMessage, "legacy-message")

    assert conversation.title == "Historique existant"
    assert conversation.is_title_auto is False
    assert message.conversation_id == conversation.id
    assert message.message_type == "message"
    engine.dispose()


def test_streamed_chat_is_saved_in_the_requested_conversation(
    conversation_client,
    monkeypatch
):
    client, notebook_id, _ = conversation_client
    conversation = client.post(
        f"/api/notebooks/{notebook_id}/conversations",
        json={}
    ).json()
    monkeypatch.setattr(
        chat_routes,
        "prepare_question",
        AsyncMock(return_value=(
            [{"role": "user", "content": "question"}],
            {
                "sources": [],
                "retrieved_count": 0,
                "included_count": 0,
                "context_characters": 0,
                "truncated": False,
                "timings": {}
            }
        ))
    )

    response = client.post(
        "/api/chat/stream",
        json={
            "question": "Question pour ce chat",
            "notebook_id": notebook_id,
            "conversation_id": conversation["id"]
        }
    )

    assert response.status_code == 200
    assert "event: done" in response.text
    messages = client.get(
        f"/api/notebooks/{notebook_id}/conversations/"
        f"{conversation['id']}/messages"
    ).json()
    assert [message["role"] for message in messages] == ["user", "assistant"]
    assert messages[0]["conversation_id"] == conversation["id"]


def test_tool_results_are_saved_to_the_selected_conversation(
    conversation_client,
    monkeypatch
):
    client, notebook_id, _ = conversation_client
    conversation = client.post(
        f"/api/notebooks/{notebook_id}/conversations",
        json={}
    ).json()
    monkeypatch.setattr(
        chat_routes,
        "prepare_question",
        AsyncMock(return_value=(
            [{"role": "system", "content": "instructions"}],
            {
                "sources": [{
                    "source_id": 1,
                    "file_name": "cours.pdf",
                    "pages": [1],
                    "page_reference": "p. 1"
                }],
                "context": "document context"
            }
        ))
    )
    monkeypatch.setattr(
        chat_routes.LocalLLMClient,
        "generate",
        AsyncMock(return_value="Résumé généré.")
    )

    response = client.post(
        f"/api/notebooks/{notebook_id}/tools/summary",
        json={"conversation_id": conversation["id"]}
    )

    assert response.status_code == 200
    messages = client.get(
        f"/api/notebooks/{notebook_id}/conversations/"
        f"{conversation['id']}/messages"
    ).json()
    assert [message["message_type"] for message in messages] == [
        "tool_request",
        "tool_result"
    ]
    assert messages[-1]["content"] == "Résumé généré."
    assert messages[-1]["tool_name"] == "summary"
