
from functools import lru_cache

from langchain_huggingface import HuggingFaceEmbeddings

from app.core.config import settings


@lru_cache(maxsize=1)
def get_embedding_model() -> HuggingFaceEmbeddings:
    """
    Charge une seule instance du modèle d'embeddings.
    Les documents utilisent le préfixe passage:
    Les questions utilisent le préfixe query:
    """

    embeddings = HuggingFaceEmbeddings(
        model_name=settings.EMBEDDING_MODEL,
        cache_folder=settings.MODEL_CACHE_DIR,
        model_kwargs={
            "device": settings.EMBEDDING_DEVICE
        },
        encode_kwargs={
            "prompt": "passage: ",
            "normalize_embeddings": True,
            "batch_size": 16
        },
        query_encode_kwargs={
            "prompt": "query: ",
            "normalize_embeddings": True
        }
    )

    return embeddings
