"""Embeddings via an OpenAI-compatible /embeddings endpoint."""

import math

import asyncio

from ..config import settings
from .llm import LLMError, post_with_retry

BATCH = 10  # small batches: each text counts toward the provider's per-minute request limit
MAX_CHARS = 3000
PAUSE = 1.0  # seconds between batches, to stay under per-minute limits


def parse_embeddings(payload: dict, expected: int) -> list[list[float]]:
    """Providers differ: some (e.g. Gemini's OpenAI-compatible endpoint) omit `index`; then the order is the order."""
    data = payload.get("data") or []
    if all("index" in d for d in data):
        data = sorted(data, key=lambda d: d["index"])
    vectors = [d["embedding"] for d in data]
    if len(vectors) != expected:
        raise LLMError(f"Embedding response has {len(vectors)} vectors, expected {expected}")
    return vectors


async def embed(texts: list[str]) -> list[list[float]]:
    base = (settings.embedding_base_url or settings.llm_base_url).rstrip("/")
    key = settings.embedding_api_key or settings.llm_api_key
    if not key:
        raise LLMError("LLM_API_KEY (or EMBEDDING_API_KEY) is not set")
    out: list[list[float]] = []
    for i in range(0, len(texts), BATCH):
        if i:
            await asyncio.sleep(PAUSE)
        batch = [t[:MAX_CHARS] or " " for t in texts[i : i + BATCH]]
        resp = await post_with_retry(
            f"{base}/embeddings", {"model": settings.embedding_model, "input": batch}, key
        )
        if resp.status_code != 200:
            raise LLMError(f"Embedding request failed: {resp.status_code} {resp.text[:300]}")
        out.extend(parse_embeddings(resp.json(), len(batch)))
    return out


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0
