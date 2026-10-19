"""Two-stage matching.

1. Cheap: embedding similarity shortlists the jobs closest to the profile.
2. Precise: for each shortlisted job the posting is turned into a target spec (cached, shared with tailoring)
   and compared with the profile IN CODE. The score is an explicit formula, so it is explainable and the
   LLM cannot credit a skill the profile does not show.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Job, Match, ProfileRow
from ..schemas.jobspec import JobSpec
from ..schemas.profile import Profile
from . import jobspec
from .embeddings import cosine, embed
from .skills import covers
from .texts import job_text, profile_text  # noqa: F401  (re-exported for other services)

# Weights of the score. When the posting lists no must-haves their weight moves to the other parts.
W_MUST, W_NICE, W_SIM = 0.65, 0.15, 0.20
# Typical cosine range for related texts; maps similarity onto 0..1
SIM_LOW, SIM_HIGH = 0.3, 0.8
EMBED_CHUNK = 20


@dataclass
class Assessment:
    score: int
    matched_skills: list[str]
    missing_skills: list[str]
    summary: str


def _sim01(similarity: float) -> float:
    return min(1.0, max(0.0, (similarity - SIM_LOW) / (SIM_HIGH - SIM_LOW)))


def score_match(profile: Profile, spec: JobSpec, similarity: float) -> Assessment:
    text = profile_text(profile)
    must_hit = [s for s in spec.must_have if covers(text, s)]
    must_miss = [s for s in spec.must_have if s not in must_hit]
    nice_hit = [s for s in spec.nice_to_have if covers(text, s)]

    parts: list[tuple[float, float]] = [(W_SIM, _sim01(similarity))]
    if spec.must_have:
        parts.append((W_MUST, len(must_hit) / len(spec.must_have)))
    if spec.nice_to_have:
        parts.append((W_NICE, len(nice_hit) / len(spec.nice_to_have)))
    total_weight = sum(w for w, _ in parts)
    score = round(100 * sum(w * v for w, v in parts) / total_weight)

    matched = must_hit + nice_hit
    return Assessment(score, matched, must_miss, summarize(matched, must_miss))


def summarize(matched: list[str], missing: list[str]) -> str:
    if matched and missing:
        return f"You match {', '.join(matched[:4])}; missing {', '.join(missing[:3])}."
    if matched:
        return f"You match {', '.join(matched[:4])}. No key requirement is missing."
    if missing:
        return f"Key requirements missing: {', '.join(missing[:3])}."
    return "The posting lists no specific skills; the score is based on text similarity."


async def ensure_embeddings(session: Session, profile_row: ProfileRow, jobs: list[Job]) -> None:
    if profile_row.embedding is None:
        [profile_row.embedding] = await embed([profile_text(Profile.model_validate(profile_row.data))])
    session.commit()
    missing = [j for j in jobs if j.embedding is None]
    # saved chunk by chunk: if the provider's quota runs out midway, finished work is kept for the next run
    for i in range(0, len(missing), EMBED_CHUNK):
        chunk = missing[i : i + EMBED_CHUNK]
        for job, vec in zip(chunk, await embed([job_text(j) for j in chunk])):
            job.embedding = vec
        session.commit()


async def run_matching(session: Session, profile_row: ProfileRow, top_n: int = 10) -> list[Match]:
    profile = Profile.model_validate(profile_row.data)
    jobs = list(session.scalars(select(Job)).all())
    if not jobs:
        return []
    await ensure_embeddings(session, profile_row, jobs)

    ranked = sorted(jobs, key=lambda j: cosine(profile_row.embedding, j.embedding), reverse=True)[:top_n]
    existing = {
        m.job_id: m for m in session.scalars(select(Match).where(Match.profile_id == profile_row.id)).all()
    }
    results: list[Match] = []
    for job in ranked:
        similarity = cosine(profile_row.embedding, job.embedding)
        # specs are cached per job, so only never-seen jobs cost an LLM call; scoring itself is free
        spec = await jobspec.get_or_create_spec(session, job)
        a = score_match(profile, spec, similarity)
        match = existing.get(job.id)
        if match is None:
            match = Match(profile_id=profile_row.id, job_id=job.id)
            session.add(match)
        match.similarity, match.score, match.summary = similarity, a.score, a.summary
        match.matched_skills, match.missing_skills = a.matched_skills, a.missing_skills
        session.commit()
        results.append(match)
    return sorted(results, key=lambda m: m.score, reverse=True)
