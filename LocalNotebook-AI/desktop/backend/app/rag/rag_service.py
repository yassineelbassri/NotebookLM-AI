
from starlette.concurrency import run_in_threadpool
from time import perf_counter

from app.rag.retriever import search_documents, search_documents_with_timing
from app.rag.context_builder import build_context
from app.llm.prompt_builder import build_rag_messages
from app.llm.client import LocalLLMClient


async def ask_question(
    question: str,
    notebook_id: str = "default",
    k: int = 4,
    max_context_chars: int = 12000,
    temperature: float = 0.3,
    max_tokens: int = 800
) -> dict:
    """
    Orchestre le pipeline RAG complet :
    Retrieval -> Context -> Prompt -> LLM.
    """

    if not question or not question.strip():
        raise ValueError("La question ne doit pas être vide.")

    # 1. Recherche des passages pertinents
    documents = await run_in_threadpool(
        search_documents,
        question,
        notebook_id,
        k
    )

    # 2. Aucun document pertinent trouvé
    if not documents:
        return {
            "answer": (
                "Je n'ai trouvé aucun passage pertinent "
                "dans les documents de ce notebook."
            ),
            "sources": [],
            "retrieved_count": 0,
            "included_count": 0,
            "context_characters": 0,
            "truncated": False
        }

    # 3. Construction du contexte documentaire
    context_data = build_context(
        question=question,
        documents=documents,
        max_context_chars=max_context_chars
    )

    # 4. Construction des messages pour le LLM
    messages = build_rag_messages(
        question=question,
        context_data=context_data
    )

    # 5. Génération de la réponse
    llm = LocalLLMClient()

    answer = await llm.generate(
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens
    )

    # 6. Résultat structuré
    return {
        "answer": answer,
        "sources": context_data["sources"],
        "retrieved_count": context_data["retrieved_count"],
        "included_count": context_data["included_count"],
        "context_characters": context_data["context_characters"],
        "truncated": context_data["truncated"]
    }


async def prepare_question(
    question: str,
    notebook_id: str,
    k: int,
    max_context_chars: int
) -> tuple[list[dict], dict]:
    if not question or not question.strip():
        raise ValueError("La question ne doit pas être vide.")

    pipeline_start = perf_counter()

    documents, timing = await run_in_threadpool(
        search_documents_with_timing,
        question,
        notebook_id,
        k
    )
    timing["pipeline_before_context_ms"] = round(
        (perf_counter() - pipeline_start) * 1000,
        2
    )

    context_start = perf_counter()
    context_data = build_context(
        question=question,
        documents=documents,
        max_context_chars=max_context_chars
    )
    timing["context_build_ms"] = round(
        (perf_counter() - context_start) * 1000,
        2
    )

    prompt_start = perf_counter()
    messages = build_rag_messages(
        question=question,
        context_data=context_data
    )
    timing["prompt_build_ms"] = round(
        (perf_counter() - prompt_start) * 1000,
        2
    )
    timing["pre_llm_ms"] = round(
        (perf_counter() - pipeline_start) * 1000,
        2
    )

    context_data["timings"] = timing
    return messages, context_data
