
from sqlalchemy import inspect, select, text
from sqlalchemy.orm import Session

from app.db.database import engine, Base
from app.db.models import ChatMessage, Notebook, NotebookConversation


def init_database():

    _migrate_chat_messages()
    Base.metadata.create_all(bind=engine)
    _ensure_notebook_conversations()

    print("===== DATABASE INITIALIZATION =====")
    print("Tables created successfully!")

    for table_name in Base.metadata.tables:
        print("-", table_name)


def _migrate_chat_messages():
    inspector = inspect(engine)
    if "chat_messages" not in inspector.get_table_names():
        return

    columns = {
        column["name"]
        for column in inspector.get_columns("chat_messages")
    }
    alterations = {
        "conversation_id": "VARCHAR(36)",
        "message_type": "VARCHAR(30) NOT NULL DEFAULT 'message'",
        "tool_name": "VARCHAR(50)"
    }
    with engine.begin() as connection:
        for name, column_type in alterations.items():
            if name not in columns:
                connection.execute(
                    text(
                        f"ALTER TABLE chat_messages "
                        f"ADD COLUMN {name} {column_type}"
                    )
                )


def _ensure_notebook_conversations():
    with Session(engine) as db:
        notebooks = db.scalars(select(Notebook)).all()
        for notebook in notebooks:
            old_messages = db.scalars(
                select(ChatMessage)
                .where(
                    ChatMessage.notebook_id == notebook.id,
                    ChatMessage.conversation_id.is_(None)
                )
                .order_by(ChatMessage.created_at.asc())
            ).all()
            if old_messages:
                history = db.scalar(
                    select(NotebookConversation)
                    .where(
                        NotebookConversation.notebook_id == notebook.id,
                        NotebookConversation.title == "Historique existant"
                    )
                    .limit(1)
                )
                if history is None:
                    history = NotebookConversation(
                        notebook_id=notebook.id,
                        title="Historique existant",
                        is_title_auto=False
                    )
                    db.add(history)
                    db.flush()
                for message in old_messages:
                    message.conversation_id = history.id

            conversation_exists = db.scalar(
                select(NotebookConversation.id)
                .where(NotebookConversation.notebook_id == notebook.id)
                .limit(1)
            )
            if conversation_exists is None:
                db.add(NotebookConversation(notebook_id=notebook.id))
        db.commit()


if __name__ == "__main__":
    init_database()
