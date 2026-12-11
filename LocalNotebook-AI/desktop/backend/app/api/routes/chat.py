
import json
from time import perf_counter
from uuid import uuid4
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Body, HTTPException, Response, status
import httpx
from fastapi.responses import StreamingResponse
from fastapi import Depends
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.db.database import get_db, SessionLocal
from app.db.models import (
    ChatMessage,
    Notebook,
    NotebookConversation,
    utc_now
)
from app.schemas.chat import (
    ChatMessageResponse,
    ConversationCreate,
    ConversationResponse,
    ConversationUpdate,
    ToolRequest,
    ToolResponse
)

from app.schemas.chat import ChatRequest, ChatResponse
from app.rag.rag_service import ask_question, prepare_question
from app.llm.client import LocalLLMClient


router = APIRouter(
    prefix="/api",
    tags=["Chat"]
)

TOOL_LABELS = {
    "summary": "Résumé",
    "questions": "Questions suggérées",
    "quiz": "QCM",
    "flashcards": "Fiches de révision"
}


def persist_chat_exchange(
    notebook_id: str,
    question: str,
    answer: str,
    sources: list[dict] | None = None,
    conversation_id: str | None = None
) -> None:
    with SessionLocal() as db:
        notebook = db.get(Notebook, notebook_id)
        if notebook is None:
            return

        created_at = utc_now()
        conversation = None
        if conversation_id is not None:
            conversation = db.get(NotebookConversation, conversation_id)
            if conversation is None or conversation.notebook_id != notebook_id:
                raise ValueError("Conversation introuvable dans ce notebook.")

            first_user_message = db.scalar(
                select(ChatMessage.id)
                .where(
                    ChatMessage.conversation_id == conversation.id,
                    ChatMessage.role == "user"
                )
                .limit(1)
            )
            if conversation.is_title_auto and first_user_message is None:
                conversation.title = automatic_title(question)
                conversation.is_title_auto = False
            conversation.updated_at = created_at + timedelta(microseconds=1)

        db.add(ChatMessage(
            notebook_id=notebook_id,
            conversation_id=conversation_id,
            role="user",
            content=question,
            created_at=created_at
        ))
        db.add(ChatMessage(
            notebook_id=notebook_id,
            conversation_id=conversation_id,
            role="assistant",
            content=answer,
            created_at=created_at + timedelta(microseconds=1),
            sources_json=json.dumps(
                sources or [],
                ensure_ascii=False
            )
        ))
        db.commit()


def persist_tool_exchange(
    notebook_id: str,
    conversation_id: str,
    tool: str,
    answer: str,
    sources: list[dict]
) -> None:
    label = TOOL_LABELS[tool]
    with SessionLocal() as db:
        conversation = db.get(NotebookConversation, conversation_id)
        if conversation is None or conversation.notebook_id != notebook_id:
            raise ValueError("Conversation introuvable dans ce notebook.")

        if conversation.is_title_auto:
            conversation.title = label
            conversation.is_title_auto = False
        created_at = utc_now()
        conversation.updated_at = created_at + timedelta(microseconds=1)
        db.add(ChatMessage(
            notebook_id=notebook_id,
            conversation_id=conversation_id,
            role="user",
            message_type="tool_request",
            tool_name=tool,
            content=f"Générer : {label}",
            created_at=created_at
        ))
        db.add(ChatMessage(
            notebook_id=notebook_id,
            conversation_id=conversation_id,
            role="assistant",
            message_type="tool_result",
            tool_name=tool,
            content=answer,
            created_at=created_at + timedelta(microseconds=1),
            sources_json=json.dumps(sources, ensure_ascii=False)
        ))
        db.commit()


def automatic_title(question: str) -> str:
    title = " ".join(question.split())
    return f"{title[:57].rstrip()}..." if len(title) > 60 else title


def require_conversation(
    db: Session,
    notebook_id: str,
    conversation_id: str
) -> NotebookConversation:
    conversation = db.get(NotebookConversation, conversation_id)
    if conversation is None or conversation.notebook_id != notebook_id:
        raise HTTPException(
            status_code=404,
            detail="Conversation introuvable dans ce notebook."
        )
    return conversation


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, db: Session = Depends(get_db)):
    """
    Reçoit une question et retourne une réponse
    générée à partir des documents du notebook.
    """

    try:
        if request.conversation_id is not None:
            require_conversation(
                db,
                request.notebook_id,
                request.conversation_id
            )
        result = await ask_question(
            question=request.question,
            notebook_id=request.notebook_id,
            k=request.k,
            max_context_chars=request.max_context_chars,
            temperature=request.temperature,
            max_tokens=request.max_tokens
        )

        response = ChatResponse(**result)
        persist_chat_exchange(
            notebook_id=request.notebook_id,
            question=request.question,
            answer=response.answer,
            sources=[
                source.model_dump()
                for source in response.sources
            ],
            conversation_id=request.conversation_id
        )
        return response

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail=(
                "Impossible de communiquer avec "
                "le serveur LLM local."
            )
        )


@router.post("/chat/stream")
async def chat_stream(
    request: ChatRequest,
    db: Session = Depends(get_db)
):
    request_start = perf_counter()
    try:
        if request.conversation_id is not None:
            require_conversation(
                db,
                request.notebook_id,
                request.conversation_id
            )
        messages, context_data = await prepare_question(
            question=request.question,
            notebook_id=request.notebook_id,
            k=request.k,
            max_context_chars=request.max_context_chars
        )
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    async def event_stream():
        sources_payload = {
            "sources": context_data["sources"],
            "retrieved_count": context_data["retrieved_count"],
            "included_count": context_data["included_count"],
            "context_characters": context_data["context_characters"],
            "truncated": context_data["truncated"],
            "timings": context_data["timings"]
        }
        yield (
            "event: sources\n"
            f"data: {json.dumps(sources_payload, ensure_ascii=False)}\n\n"
        )

        if context_data["included_count"] == 0:
            answer = (
                "Je n'ai trouvé aucun passage pertinent "
                "dans les documents de ce notebook."
            )
            done_payload = {
                "answer": answer,
                "sources": [],
                "retrieved_count": 0,
                "included_count": 0,
                "context_characters": 0,
                "truncated": False,
                "timings": {
                    **context_data["timings"],
                    "llm_first_token_ms": None,
                    "llm_generation_ms": 0,
                    "total_request_ms": round(
                        (perf_counter() - request_start) * 1000,
                        2
                    )
                }
            }
            persist_chat_exchange(
                notebook_id=request.notebook_id,
                question=request.question,
                answer=answer,
                sources=[],
                conversation_id=request.conversation_id
            )
            yield (
                "event: done\n"
                f"data: {json.dumps(done_payload, ensure_ascii=False)}\n\n"
            )
            return

        llm = LocalLLMClient()
        answer_parts: list[str] = []
        first_token_ms: float | None = None
        generation_start = perf_counter()

        try:
            async for delta in llm.stream_generate(
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens
            ):
                if first_token_ms is None:
                    first_token_ms = round(
                        (perf_counter() - generation_start) * 1000,
                        2
                    )
                answer_parts.append(delta)
                payload = json.dumps(
                    {"delta": delta},
                    ensure_ascii=False
                )
                yield f"event: delta\ndata: {payload}\n\n"
        except httpx.HTTPError:
            yield (
                "event: error\n"
                "data: {\"detail\":\"Impossible de communiquer "
                "avec le serveur LLM local.\"}\n\n"
            )
            return

        done_payload = {
            "answer": "".join(answer_parts),
            "sources": context_data["sources"],
            "retrieved_count": context_data["retrieved_count"],
            "included_count": context_data["included_count"],
            "context_characters": context_data["context_characters"],
            "truncated": context_data["truncated"],
            "timings": {
                **context_data["timings"],
                "llm_first_token_ms": first_token_ms,
                "llm_generation_ms": round(
                    (perf_counter() - generation_start) * 1000,
                    2
                ),
                "total_request_ms": round(
                    (perf_counter() - request_start) * 1000,
                    2
                )
            }
        }
        persist_chat_exchange(
            notebook_id=request.notebook_id,
            question=request.question,
            answer=done_payload["answer"],
            sources=done_payload["sources"],
            conversation_id=request.conversation_id
        )
        yield (
            "event: done\n"
            f"data: {json.dumps(done_payload, ensure_ascii=False)}\n\n"
        )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


@router.get(
    "/notebooks/{notebook_id}/conversations",
    response_model=list[ConversationResponse]
)
def list_conversations(
    notebook_id: str,
    db: Session = Depends(get_db)
):
    if db.get(Notebook, notebook_id) is None:
        raise HTTPException(status_code=404, detail="Notebook introuvable.")

    statement = (
        select(NotebookConversation)
        .where(NotebookConversation.notebook_id == notebook_id)
        .order_by(
            NotebookConversation.updated_at.desc(),
            NotebookConversation.created_at.desc()
        )
    )
    return list(db.scalars(statement).all())


@router.post(
    "/notebooks/{notebook_id}/conversations",
    response_model=ConversationResponse,
    status_code=status.HTTP_201_CREATED
)
def create_conversation(
    notebook_id: str,
    data: ConversationCreate,
    db: Session = Depends(get_db)
):
    if db.get(Notebook, notebook_id) is None:
        raise HTTPException(status_code=404, detail="Notebook introuvable.")
    title = data.title.strip()
    if not title:
        raise HTTPException(
            status_code=422,
            detail="Le titre de la conversation est obligatoire."
        )

    conversation = NotebookConversation(
        notebook_id=notebook_id,
        title=title,
        is_title_auto=title == "Nouvelle conversation"
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.get(
    "/notebooks/{notebook_id}/conversations/{conversation_id}/messages",
    response_model=list[ChatMessageResponse]
)
def get_conversation_messages(
    notebook_id: str,
    conversation_id: str,
    db: Session = Depends(get_db)
):
    require_conversation(db, notebook_id, conversation_id)
    statement = (
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
    )
    return list(db.scalars(statement).all())


@router.delete(
    "/notebooks/{notebook_id}/conversations/{conversation_id}/messages"
)
def clear_conversation_messages(
    notebook_id: str,
    conversation_id: str,
    db: Session = Depends(get_db)
):
    require_conversation(db, notebook_id, conversation_id)
    statement = select(ChatMessage).where(
        ChatMessage.conversation_id == conversation_id
    )
    for message in db.scalars(statement).all():
        db.delete(message)
    db.commit()
    return {"status": "cleared"}


@router.patch(
    "/notebooks/{notebook_id}/conversations/{conversation_id}",
    response_model=ConversationResponse
)
def rename_conversation(
    notebook_id: str,
    conversation_id: str,
    data: ConversationUpdate,
    db: Session = Depends(get_db)
):
    conversation = require_conversation(db, notebook_id, conversation_id)
    title = data.title.strip()
    if not title:
        raise HTTPException(
            status_code=422,
            detail="Le titre de la conversation est obligatoire."
        )
    conversation.title = title
    conversation.is_title_auto = False
    conversation.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conversation)
    return conversation


@router.delete(
    "/notebooks/{notebook_id}/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_conversation(
    notebook_id: str,
    conversation_id: str,
    db: Session = Depends(get_db)
):
    conversation = require_conversation(db, notebook_id, conversation_id)
    db.delete(conversation)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/notebooks/{notebook_id}/chat/history",
    response_model=list[ChatMessageResponse]
)
def get_chat_history(
    notebook_id: str,
    db: Session = Depends(get_db)
):
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise HTTPException(status_code=404, detail="Notebook introuvable.")

    statement = (
        select(ChatMessage)
        .where(ChatMessage.notebook_id == notebook_id)
        .order_by(ChatMessage.created_at.asc())
    )
    return list(db.scalars(statement).all())


@router.delete("/notebooks/{notebook_id}/chat/history")
def clear_chat_history(
    notebook_id: str,
    db: Session = Depends(get_db)
):
    notebook = db.get(Notebook, notebook_id)
    if notebook is None:
        raise HTTPException(status_code=404, detail="Notebook introuvable.")

    statement = select(ChatMessage).where(
        ChatMessage.notebook_id == notebook_id
    )
    for message in db.scalars(statement).all():
        db.delete(message)

    db.commit()
    return {"status": "cleared"}


@router.post(
    "/notebooks/{notebook_id}/tools/{tool}",
    response_model=ToolResponse
)
async def generate_notebook_tool(
    notebook_id: str,
    tool: str,
    data: ToolRequest = Body(default=ToolRequest()),
    db: Session = Depends(get_db)
):
    tool_prompts = {
        "summary": (
            "Génère un résumé structuré des idées principales "
            "de tous les documents pertinents."
        ),
        "questions": (
            "Génère 8 questions pertinentes que l'utilisateur "
            "pourrait poser sur les documents."
        ),
        "quiz": (
            "Génère un QCM de 5 questions avec quatre propositions "
            "par question, une seule réponse correcte et une correction."
        ),
        "flashcards": (
            "Génère 10 fiches de révision au format "
            "Question: ... / Réponse: ..."
        )
    }

    if tool not in tool_prompts:
        raise HTTPException(status_code=404, detail="Outil inconnu.")

    if data.conversation_id is not None:
        require_conversation(db, notebook_id, data.conversation_id)

    try:
        messages, context_data = await prepare_question(
            question=tool_prompts[tool],
            notebook_id=notebook_id,
            k=8,
            max_context_chars=12000
        )

        llm = LocalLLMClient()
        answer = await llm.generate(
            messages=[
                messages[0],
                {
                    "role": "user",
                    "content": (
                        f"{tool_prompts[tool]}\n\n"
                        f"CONTEXTE DOCUMENTAIRE:\n"
                        f"{context_data['context']}\n\n"
                        "Respecte exactement le format demandé. "
                        "Base tout le contenu sur les documents fournis "
                        "et cite [Source 1], [Source 2], etc."
                    )
                }
            ],
            temperature=0.2,
            max_tokens=1200
        )

        if data.conversation_id is not None:
            persist_tool_exchange(
                notebook_id=notebook_id,
                conversation_id=data.conversation_id,
                tool=tool,
                answer=answer,
                sources=context_data["sources"]
            )
        else:
            persist_chat_exchange(
                notebook_id=notebook_id,
                question=tool_prompts[tool],
                answer=answer,
                sources=context_data["sources"]
            )

        return ToolResponse(
            tool=tool,
            answer=answer,
            sources=context_data["sources"]
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Impossible de communiquer avec le serveur LLM local."
        )
