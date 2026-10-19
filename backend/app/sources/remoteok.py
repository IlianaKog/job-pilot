import httpx

from .base import JobIn, SearchQuery, get_json, matches_role, salary_range, strip_html


class RemoteOK:
    """RemoteOK terms: link back to the original job URL (kept as-is) and credit RemoteOK as the source."""

    name = "remoteok"

    async def fetch(self, client: httpx.AsyncClient, query: SearchQuery) -> list[JobIn]:
        data = await get_json(client, "https://remoteok.com/api")
        jobs = []
        for j in data:
            if not j.get("position"):  # first element is a legal notice
                continue
            tags = j.get("tags") or []
            if not matches_role(f"{j['position']} {' '.join(tags)}", query.role):
                continue
            jobs.append(
                JobIn(
                    source=self.name,
                    external_id=str(j.get("id")),
                    title=j["position"],
                    company=j.get("company", ""),
                    url=j.get("url", ""),
                    location=j.get("location") or "Remote",
                    remote=True,
                    description=strip_html(j.get("description", "")),
                    salary=salary_range(j.get("salary_min"), j.get("salary_max"), "USD"),
                    posted_at=j.get("date"),
                    tags=tags,
                )
            )
        return jobs
