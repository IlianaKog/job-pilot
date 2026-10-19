import asyncio
import logging
import re

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Job, Search
from ..sources import JobIn, SearchQuery, build_sources

log = logging.getLogger(__name__)


def dedupe_key(job: JobIn) -> str:
    """Same company + title + location across sources counts as one job."""

    def norm(s: str) -> str:
        return re.sub(r"[\W_]+", " ", s.lower()).strip()

    return f"{norm(job.company)}|{norm(job.title)}|{norm(job.location)}"


def dedupe(jobs: list[JobIn]) -> list[JobIn]:
    """Collapse duplicates inside one batch; the longest description wins."""
    best: dict[str, JobIn] = {}
    for job in jobs:
        key = dedupe_key(job)
        if key not in best or len(job.description) > len(best[key].description):
            best[key] = job
    return list(best.values())


async def fetch_all(query: SearchQuery) -> list[JobIn]:
    sources = build_sources()
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        results = await asyncio.gather(*(s.fetch(client, query) for s in sources), return_exceptions=True)
    jobs: list[JobIn] = []
    for source, result in zip(sources, results):
        if isinstance(result, Exception):
            log.error("source %s failed: %s", source.name, result)
        else:
            log.info("source %s: %d jobs", source.name, len(result))
            jobs.extend(result)
    return dedupe(jobs)


def store_jobs(session: Session, jobs: list[JobIn]) -> int:
    """Insert jobs not seen before (by source id or dedupe key). Returns the number added."""
    added = 0
    for job in jobs:
        key = dedupe_key(job)
        exists = session.scalar(
            select(Job.id).where(
                ((Job.source == job.source) & (Job.external_id == job.external_id)) | (Job.dedupe_key == key)
            )
        )
        if exists:
            continue
        session.add(
            Job(
                source=job.source,
                external_id=job.external_id,
                dedupe_key=key,
                title=job.title,
                company=job.company,
                location=job.location,
                remote=job.remote,
                url=job.url,
                description=job.description,
                salary=job.salary,
                tags=job.tags,
                posted_at=job.posted_at,
            )
        )
        added += 1
    session.commit()
    return added


async def collect_for_search(session: Session, search: Search) -> int:
    query = SearchQuery(role=search.role, location=search.location, remote=search.remote)
    return store_jobs(session, await fetch_all(query))
