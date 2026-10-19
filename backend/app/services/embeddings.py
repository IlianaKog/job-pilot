"""Embeddings via an OpenAI-compatible /embeddings endpoint."""

import math

from ..config import settings
from .llm import LLMError, post_with_retry

BATCH = 20
MAX_CHARS = 6000


async def embed(texts: list[str]) -> list[list[float]]:
    base = (settings.embedding_base_url or settings.llm_base_url).rstrip("/")
    key = settings.embedding_api_key or settings.llm_api_key
    if not key:
        raise LLMError("LLM_API_KEY (or EMBEDDING_API_KEY) is not set")
    out: list[list[float]] = []
    for i in range(0, len(texts), BATCH):
        batch = [t[:MAX_CHARS] or " " for t in texts[i : i + BATCH]]
        resp = await post_with_retry(
            f"{base}/embeddings", {"model": settings.embedding_model, "input": batch}, key
        )
        if resp.status_code != 200:
            raise LLMError(f"Embedding request failed: {resp.status_code} {resp.text[:300]}")
        data = sorted(resp.json()["data"], key=lambda d: d["index"])
        out.extend(d["embedding"] for d in data)
    return out


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0
