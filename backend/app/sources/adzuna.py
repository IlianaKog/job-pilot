import re

import httpx

from .base import JobIn, SearchQuery, get_json, salary_range


class Adzuna:
    """Needs a free API key from developer.adzuna.com. Country is an Adzuna code (gr, gb, de, ...)."""

    name = "adzuna"

    def __init__(self, app_id: str, app_key: str, country: str = "gr"):
        self.app_id, self.app_key, self.country = app_id, app_key, country

    # Adzuna already searches by location (`where`) and may use local place names, so the
    # app-side location filter is skipped for it
    filters_location = True

    async def fetch(self, client: httpx.AsyncClient, query: SearchQuery) -> list[JobIn]:
        params = {"app_id": self.app_id, "app_key": self.app_key, "what": query.role, "results_per_page": 50}
        if query.location and not query.remote:
            params["where"] = query.location
        data = await get_json(client, f"https://api.adzuna.com/v1/api/jobs/{self.country}/search/1", **params)
        return [
            JobIn(
                source=self.name,
                external_id=str(j["id"]),
                title=j["title"],
                company=(j.get("company") or {}).get("display_name", ""),
                url=j["redirect_url"],
                location=(j.get("location") or {}).get("display_name", ""),
                remote=bool(re.search(r"remote|τηλεργασία", f"{j['title']} {j.get('description', '')}", re.I)),
                description=j.get("description", ""),
                salary=salary_range(j.get("salary_min"), j.get("salary_max")),
                posted_at=j.get("created"),
                tags=[j["category"]["label"]] if j.get("category") else [],
            )
            for j in data.get("results", [])
        ]
