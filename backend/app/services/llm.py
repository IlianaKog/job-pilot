"""Provider-agnostic LLM client (OpenAI-compatible chat completions) with validated JSON output."""

import asyncio
import json
import re

from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from ..config import settings

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


RETRYABLE = {429, 500, 502, 503, 504}
BACKOFF = (2, 5, 12)  # seconds to wait before retry 1, 2, 3


MAX_SERVER_DELAY = 65  # never wait longer than this for a server-suggested delay


def retry_delay(resp: httpx.Response | None) -> float | None:
    """Delay the server asks for: Retry-After header, or Google's `"retryDelay": "34s"` in the body."""
    if resp is None:
        return None
    header = resp.headers.get("retry-after")
    if header and header.replace(".", "", 1).isdigit():
        return min(float(header), MAX_SERVER_DELAY)
    match = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', resp.text)
    return min(float(match.group(1)), MAX_SERVER_DELAY) if match else None


async def post_with_retry(url: str, body: dict, api_key: str) -> httpx.Response:
    """POST with retries on transient errors (rate limit / overloaded model)."""
    resp = None
    async with httpx.AsyncClient(timeout=120) as client:
        for attempt in range(len(BACKOFF) + 1):
            try:
                resp = await client.post(url, json=body, headers={"Authorization": f"Bearer {api_key}"})
            except httpx.TransportError:
                resp = None
            if resp is not None and resp.status_code not in RETRYABLE:
                return resp
            if attempt < len(BACKOFF):
                await asyncio.sleep(retry_delay(resp) or BACKOFF[attempt])
    if resp is None:
        raise LLMError("LLM request failed: could not reach the provider")
    return resp


async def chat(system: str, user: str, *, json_mode: bool = True) -> str:
    if not settings.llm_api_key:
        raise LLMError("LLM_API_KEY is not set")
    body: dict = {
        "model": settings.llm_model,
        "temperature": 0.1,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    resp = await post_with_retry(url, body, settings.llm_api_key)
    if resp.status_code in RETRYABLE and settings.llm_fallback_model:
        body["model"] = settings.llm_fallback_model
        resp = await post_with_retry(url, body, settings.llm_api_key)
    if resp.status_code != 200:
        raise LLMError(f"LLM request failed: {resp.status_code} {resp.text[:300]}")
    return resp.json()["choices"][0]["message"]["content"]


def _extract_json(text: str) -> object:
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1).strip()
    return json.loads(text)


async def complete_json(system: str, user: str, schema: type[T], *, retries: int = 2) -> T:
    """Call the LLM and validate the answer against `schema`; on bad output, retry with the error."""
    prompt = user
    last_error = ""
    for _ in range(retries + 1):
        content = await chat(system, prompt)
        try:
            return schema.model_validate(_extract_json(content))
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = str(exc)[:500]
            prompt = f"{user}\n\nYour previous answer was invalid ({last_error}). Return only valid JSON."
    raise LLMError(f"LLM returned invalid JSON after {retries + 1} attempts: {last_error}")
