import asyncio

import httpx

from .base import JobIn, SearchQuery, get_json, matches_role, strip_html


class Greenhouse:
    """One public Greenhouse board per company token, e.g. 'stripe', 'gitlab'."""

    name = "greenhouse"

    def __init__(self, boards: list[str]):
        self.boards = boards

    async def _board(self, client: httpx.AsyncClient, board: str, query: SearchQuery) -> list[JobIn]:
        data = await get_json(client, f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs", content="true")
        jobs = []
        for j in data.get("jobs", []):
            if not matches_role(j["title"], query.role):
                continue
            loc = (j.get("location") or {}).get("name", "")
            jobs.append(
                JobIn(
                    source=self.name,
                    external_id=f"{board}:{j['id']}",
                    title=j["title"],
                    company=board,
                    url=j["absolute_url"],
                    location=loc,
                    remote="remote" in loc.lower(),
                    # content is entity-escaped HTML: unescape, then strip tags
                    description=strip_html(strip_html(j.get("content", ""))),
                    posted_at=j.get("updated_at"),
                    tags=[d["name"] for d in j.get("departments", [])],
                )
            )
        return jobs

    async def fetch(self, client: httpx.AsyncClient, query: SearchQuery) -> list[JobIn]:
        results = await asyncio.gather(*(self._board(client, b, query) for b in self.boards), return_exceptions=True)
        return [job for r in results if not isinstance(r, Exception) for job in r]
