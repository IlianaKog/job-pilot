import httpx

from .base import JobIn, SearchQuery, get_json, strip_html


class Remotive:
    name = "remotive"

    async def fetch(self, client: httpx.AsyncClient, query: SearchQuery) -> list[JobIn]:
        data = await get_json(client, "https://remotive.com/api/remote-jobs", search=query.role, limit=100)
        return [
            JobIn(
                source=self.name,
                external_id=str(j["id"]),
                title=j["title"],
                company=j["company_name"],
                url=j["url"],
                location=j.get("candidate_required_location") or "Remote",
                remote=True,
                description=strip_html(j.get("description", "")),
                salary=j.get("salary") or None,
                posted_at=j.get("publication_date"),
                tags=[t for t in [j.get("category"), *j.get("tags", [])] if t],
            )
            for j in data.get("jobs", [])
        ]
