import asyncio
import logging
import re

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Job, Search, SearchJob
from ..sources import JobIn, SearchQuery, build_sources
from .location import matches_location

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


def filter_by_location(jobs: list[JobIn], query: SearchQuery, source_filters: bool = False) -> list[JobIn]:
    """Drop jobs outside the requested place. Sources that already searched by place only get the remote rule."""
    wanted = None if source_filters else query.location
    return [j for j in jobs if matches_location(j.location, j.remote, wanted, query.remote)]


async def fetch_all(query: SearchQuery) -> list[JobIn]:
    sources = build_sources()
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
        results = await asyncio.gather(*(s.fetch(client, query) for s in sources), return_exceptions=True)
    jobs: list[JobIn] = []
    for source, result in zip(sources, results):
        if isinstance(result, Exception):
            log.error("source %s failed: %s", source.name, result)
        else:
            kept = filter_by_location(result, query, getattr(source, "filters_location", False))
            log.info("source %s: %d jobs, %d after location filter", source.name, len(result), len(kept))
            jobs.extend(kept)
    return dedupe(jobs)


def store_jobs(session: Session, jobs: list[JobIn], search: Search | None = None) -> int:
    """Insert jobs not seen before (by source id or dedupe key) and link every job to `search`.

    Returns the number of new jobs.
    """
    added = 0
    for job in jobs:
        key = dedupe_key(job)
        job_id = session.scalar(
            select(Job.id).where(
                ((Job.source == job.source) & (Job.external_id == job.external_id)) | (Job.dedupe_key == key)
            )
        )
        if job_id is None:
            row = _new_job(job, key)
            session.add(row)
            session.flush()
            job_id = row.id
            added += 1
        if search is not None and not session.scalar(
            select(SearchJob.id).where(SearchJob.search_id == search.id, SearchJob.job_id == job_id)
        ):
            session.add(SearchJob(search_id=search.id, job_id=job_id))
    session.commit()
    return added


def _new_job(job: JobIn, key: str) -> Job:
    return Job(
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


async def collect_for_search(session: Session, search: Search) -> tuple[int, int]:
    """Returns (new jobs, jobs found by this run after filtering)."""
    query = SearchQuery(role=search.role, location=search.location, remote=search.remote)
    jobs = await fetch_all(query)
    return store_jobs(session, jobs, search), len(jobs)
