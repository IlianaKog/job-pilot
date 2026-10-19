import html
import re
from dataclasses import dataclass, field
from typing import Protocol

import httpx

USER_AGENT = "JobPilot/0.1 (personal job search)"


@dataclass
class SearchQuery:
    role: str
    location: str | None = None
    remote: bool = False


@dataclass
class JobIn:
    source: str
    external_id: str
    title: str
    company: str
    url: str
    location: str = ""
    remote: bool = False
    description: str = ""
    salary: str | None = None
    posted_at: str | None = None
    tags: list[str] = field(default_factory=list)


class JobSource(Protocol):
    name: str

    async def fetch(self, client: httpx.AsyncClient, query: SearchQuery) -> list[JobIn]: ...


async def get_json(client: httpx.AsyncClient, url: str, **params):
    resp = await client.get(url, params=params or None, headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    return resp.json()


def strip_html(text: str) -> str:
    text = re.sub(r"<(br|/p|/li|/div|/h\d)\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def matches_role(text: str, role: str) -> bool:
    hay = text.lower()
    return all(word in hay for word in role.lower().split())


def salary_range(low, high, currency: str = "") -> str | None:
    parts = [str(int(v)) for v in (low, high) if v]
    if not parts:
        return None
    return "–".join(parts) + (f" {currency}" if currency else "")
