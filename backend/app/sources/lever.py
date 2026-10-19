import asyncio
from datetime import datetime, timezone

import httpx

from .base import JobIn, SearchQuery, get_json, matches_role


class Lever:
    """One public Lever site per company slug, e.g. 'spotify', 'palantir'."""

    name = "lever"

    def __init__(self, companies: list[str]):
        self.companies = companies

    async def _company(self, client: httpx.AsyncClient, co: str, query: SearchQuery) -> list[JobIn]:
        data = await get_json(client, f"https://api.lever.co/v0/postings/{co}", mode="json")
        jobs = []
        for p in data:
            if not matches_role(p["text"], query.role):
                continue
            cats = p.get("categories") or {}
            loc = cats.get("location") or ""
            jobs.append(
                JobIn(
                    source=self.name,
                    external_id=f"{co}:{p['id']}",
                    title=p["text"],
                    company=co,
                    url=p["hostedUrl"],
                    location=loc,
                    remote=p.get("workplaceType") == "remote" or "remote" in loc.lower(),
                    description=p.get("descriptionPlain", ""),
                    posted_at=datetime.fromtimestamp(p["createdAt"] / 1000, timezone.utc).isoformat(),
                    tags=[t for t in (cats.get("team"), cats.get("commitment")) if t],
                )
            )
        return jobs

    async def fetch(self, client: httpx.AsyncClient, query: SearchQuery) -> list[JobIn]:
        results = await asyncio.gather(*(self._company(client, c, query) for c in self.companies), return_exceptions=True)
        return [job for r in results if not isinstance(r, Exception) for job in r]
