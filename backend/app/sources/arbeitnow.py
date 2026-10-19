from datetime import datetime, timezone

import httpx

from .base import JobIn, SearchQuery, get_json, matches_role, strip_html


class Arbeitnow:
    name = "arbeitnow"

    async def fetch(self, client: httpx.AsyncClient, query: SearchQuery) -> list[JobIn]:
        data = await get_json(client, "https://www.arbeitnow.com/api/job-board-api")
        jobs = []
        for j in data.get("data", []):
            tags = j.get("tags") or []
            if not matches_role(f"{j['title']} {' '.join(tags)}", query.role):
                continue
            if query.remote and not j.get("remote"):
                continue
            jobs.append(
                JobIn(
                    source=self.name,
                    external_id=j["slug"],
                    title=j["title"],
                    company=j["company_name"],
                    url=j["url"],
                    location=j.get("location", ""),
                    remote=bool(j.get("remote")),
                    description=strip_html(j.get("description", "")),
                    posted_at=datetime.fromtimestamp(j["created_at"], timezone.utc).isoformat(),
                    tags=tags,
                )
            )
        return jobs
