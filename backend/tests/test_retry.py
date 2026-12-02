import httpx
import pytest

from app.services import llm


class FakeClient:
    """Stands in for httpx.AsyncClient, answering with a scripted list of status codes."""

    def __init__(self, statuses):
        self.statuses = statuses

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def post(self, url, json=None, headers=None):
        code = self.statuses.pop(0)
        return httpx.Response(code, json={"ok": code == 200}, request=httpx.Request("POST", url))


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    async def instant(_):
        pass

    monkeypatch.setattr(llm.asyncio, "sleep", instant)


def test_retry_delay_reads_header_and_google_body():
    req = httpx.Request("POST", "http://x")
    assert llm.retry_delay(httpx.Response(429, headers={"retry-after": "7"}, request=req)) == 7
    body = '{"error": {"details": [{"retryDelay": "34s"}]}}'
    assert llm.retry_delay(httpx.Response(429, text=body, request=req)) == 34
    assert llm.retry_delay(httpx.Response(429, text="{}", request=req)) is None
    assert llm.retry_delay(httpx.Response(429, text='"retryDelay": "900s"', request=req)) == llm.MAX_SERVER_DELAY
    assert llm.retry_delay(None) is None


async def test_retries_503_then_succeeds(monkeypatch):
    statuses = [503, 503, 200]
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda **kw: FakeClient(statuses))
    resp = await llm.post_with_retry("http://x", {}, "k")
    assert resp.status_code == 200 and statuses == []


async def test_does_not_retry_client_errors(monkeypatch):
    statuses = [404, 200]
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda **kw: FakeClient(statuses))
    assert (await llm.post_with_retry("http://x", {}, "k")).status_code == 404
    assert statuses == [200]  # second answer was never requested


async def test_gives_up_after_all_retries(monkeypatch):
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda **kw: FakeClient([503] * 4))
    assert (await llm.post_with_retry("http://x", {}, "k")).status_code == 503


async def test_fast_mode_gives_up_after_one_retry_with_short_timeout(monkeypatch):
    statuses = [503] * 4
    seen = {}

    def client(**kw):
        seen.update(kw)
        return FakeClient(statuses)

    monkeypatch.setattr(llm.httpx, "AsyncClient", client)
    assert (await llm.post_with_retry("http://x", {}, "k", fast=True)).status_code == 503
    assert len(statuses) == 2 and seen["timeout"] == llm.FAST_TIMEOUT


@pytest.mark.parametrize("fallback, calls", [("same-model", 4), ("other-model", 8)])
async def test_fallback_equal_to_main_model_is_skipped(monkeypatch, fallback, calls):
    statuses = [503] * 8
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda **kw: FakeClient(statuses))
    monkeypatch.setattr(llm.settings, "llm_api_key", "k")
    monkeypatch.setattr(llm.settings, "llm_model", "same-model")
    monkeypatch.setattr(llm.settings, "llm_fallback_model", fallback)
    with pytest.raises(llm.LLMError, match="overloaded"):
        await llm.chat("s", "u")
    assert 8 - len(statuses) == calls
