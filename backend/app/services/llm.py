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
TIMEOUT = 120

# Interactive calls (someone is waiting on screen): one quick retry, short timeout, short waits.
FAST_BACKOFF = (2,)
FAST_TIMEOUT = 30
FAST_MAX_DELAY = 5


def retry_delay(resp: httpx.Response | None, max_delay: float = MAX_SERVER_DELAY) -> float | None:
    """Delay the server asks for: Retry-After header, or Google's `"retryDelay": "34s"` in the body."""
    if resp is None:
        return None
    header = resp.headers.get("retry-after")
    if header and header.replace(".", "", 1).isdigit():
        return min(float(header), max_delay)
    match = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', resp.text)
    return min(float(match.group(1)), max_delay) if match else None


async def post_with_retry(url: str, body: dict, api_key: str, *, fast: bool = False) -> httpx.Response:
    """POST with retries on transient errors (rate limit / overloaded model)."""
    backoff = FAST_BACKOFF if fast else BACKOFF
    max_delay = FAST_MAX_DELAY if fast else MAX_SERVER_DELAY
    resp = None
    async with httpx.AsyncClient(timeout=FAST_TIMEOUT if fast else TIMEOUT) as client:
        for attempt in range(len(backoff) + 1):
            try:
                resp = await client.post(url, json=body, headers={"Authorization": f"Bearer {api_key}"})
            except httpx.TransportError:  # includes timeouts
                resp = None
            if resp is not None and resp.status_code not in RETRYABLE:
                return resp
            if attempt < len(backoff):
                await asyncio.sleep(retry_delay(resp, max_delay) or backoff[attempt])
    if resp is None:
        raise LLMError("LLM request failed: could not reach the provider")
    return resp


async def chat(system: str, user: str, *, json_mode: bool = True, fast: bool = False) -> str:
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
    resp = await post_with_retry(url, body, settings.llm_api_key, fast=fast)
    fallback = settings.llm_fallback_model
    # a fallback equal to the main model would only repeat the same failing calls
    if resp.status_code in RETRYABLE and fallback and fallback != settings.llm_model:
        body["model"] = fallback
        resp = await post_with_retry(url, body, settings.llm_api_key, fast=fast)
    if resp.status_code == 503:
        raise LLMError("The AI model is overloaded right now (503). Please try again in a minute.")
    if resp.status_code == 429:
        raise LLMError("The AI provider's rate limit was reached (429). Please wait a minute and try again.")
    if resp.status_code != 200:
        raise LLMError(f"LLM request failed: {resp.status_code} {resp.text[:300]}")
    return resp.json()["choices"][0]["message"]["content"]


def _extract_json(text: str) -> object:
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1).strip()
    return json.loads(text)


async def complete_json(
    system: str, user: str, schema: type[T], *, retries: int = 2, fast: bool = False
) -> T:
    """Call the LLM and validate the answer against `schema`; on bad output, retry with the error.

    `fast=True` is for interactive calls: fewer, shorter retries so the user gets an answer or an error quickly.
    """
    prompt = user
    last_error = ""
    for _ in range(retries + 1):
        content = await chat(system, prompt, fast=fast)
        try:
            return schema.model_validate(_extract_json(content))
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = str(exc)[:500]
            prompt = f"{user}\n\nYour previous answer was invalid ({last_error}). Return only valid JSON."
    raise LLMError(f"LLM returned invalid JSON after {retries + 1} attempts: {last_error}")
