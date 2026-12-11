import argparse
import json
import statistics
import time
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.rag.context_builder import build_context
from app.llm.prompt_builder import build_rag_messages
from app.rag.embedding_model import get_embedding_model
from app.rag.indexer import get_vector_store


def milliseconds(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 2)


def benchmark(
    notebook_id: str,
    questions: list[str],
    k_values: list[int],
    context_values: list[int],
    repetitions: int
) -> dict:
    embeddings = get_embedding_model()
    vector_store = get_vector_store()
    runs = []

    for k in k_values:
        for max_context_chars in context_values:
            for question in questions:
                embedding_times = []
                search_times = []
                context_times = []
                prompt_times = []
                result_counts = []
                truncated_values = []

                for _ in range(repetitions):
                    start = time.perf_counter()
                    embedding = embeddings.embed_query(question)
                    embedding_times.append(milliseconds(start))

                    start = time.perf_counter()
                    documents = vector_store.max_marginal_relevance_search_by_vector(
                        embedding=embedding,
                        k=k,
                        fetch_k=max(20, k * 5),
                        lambda_mult=0.5,
                        filter={"notebook_id": notebook_id}
                    )
                    search_times.append(milliseconds(start))
                    result_counts.append(len(documents))

                    start = time.perf_counter()
                    context_data = build_context(
                        question=question,
                        documents=documents,
                        max_context_chars=max_context_chars
                    )
                    context_times.append(milliseconds(start))
                    truncated_values.append(context_data["truncated"])

                    start = time.perf_counter()
                    build_rag_messages(
                        question=question,
                        context_data=context_data
                    )
                    prompt_times.append(milliseconds(start))

                runs.append({
                    "k": k,
                    "max_context_chars": max_context_chars,
                    "question": question,
                    "embedding_ms": {
                        "mean": round(statistics.mean(embedding_times), 2),
                        "median": round(statistics.median(embedding_times), 2)
                    },
                    "chroma_search_ms": {
                        "mean": round(statistics.mean(search_times), 2),
                        "median": round(statistics.median(search_times), 2)
                    },
                    "context_build_ms": {
                        "mean": round(statistics.mean(context_times), 2),
                        "median": round(statistics.median(context_times), 2)
                    },
                    "prompt_build_ms": {
                        "mean": round(statistics.mean(prompt_times), 2),
                        "median": round(statistics.median(prompt_times), 2)
                    },
                    "retrieved_count": result_counts[-1],
                    "truncated": any(truncated_values)
                })

    return {
        "notebook_id": notebook_id,
        "repetitions": repetitions,
        "runs": runs
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--notebook",
        default="6a3ec2b1-df35-41bc-b8db-ef764a30140e"
    )
    parser.add_argument(
        "--k",
        default="2,4,8",
        help="Valeurs k separées par des virgules"
    )
    parser.add_argument(
        "--context",
        default="6000,12000",
        help="Tailles de contexte séparées par des virgules"
    )
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--output", default="rag-benchmark.json")
    args = parser.parse_args()

    questions = [
        "Quels sont les principaux cas d’usage des grands modèles de langage ?",
        "Quels sont les avantages des systèmes de recommandation ?",
        "Résume les idées principales du document."
    ]

    result = benchmark(
        notebook_id=args.notebook,
        questions=questions,
        k_values=[int(value) for value in args.k.split(",")],
        context_values=[int(value) for value in args.context.split(",")],
        repetitions=args.repetitions
    )

    with open(args.output, "w", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
