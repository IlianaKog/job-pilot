"""Step 1 of tailoring: turn a job posting into a structured 'target spec'. Sees the posting only."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Job, JobSpecRow
from ..schemas.jobspec import JobSpec
from . import llm
from .texts import job_text

SYSTEM = """You analyse a job posting and describe what the employer is looking for. You see ONLY the posting.
Return JSON:
{"must_have": [explicitly required skills/technologies, short names like "React", "Docker"],
 "nice_to_have": [skills marked as plus / preferred / bonus],
 "level": "junior|mid|senior|lead or similar",
 "role_signals": [soft signals: ownership, mentoring, collaboration with product, on-call, ...],
 "themes": [recurring topics: performance, scale, testing, startup pace, ...],
 "keywords": [the posting's own terminology worth echoing],
 "tone": "corporate" | "casual" | "neutral"}
Only include what the posting really says. Keep every list short (max 12 items)."""


async def extract_spec(job: Job) -> JobSpec:
    return await llm.complete_json(SYSTEM, f"JOB POSTING:\n{job_text(job)[:6000]}", JobSpec)


async def get_or_create_spec(session: Session, job: Job) -> JobSpec:
    """Specs are cached per job: the posting does not change, so one LLM call is enough."""
    row = session.scalar(select(JobSpecRow).where(JobSpecRow.job_id == job.id))
    if row:
        return JobSpec.model_validate(row.data)
    spec = await extract_spec(job)
    session.add(JobSpecRow(job_id=job.id, data=spec.model_dump()))
    session.commit()
    return spec
