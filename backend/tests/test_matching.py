import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import Job, ProfileRow
from app.schemas.jobspec import JobSpec
from app.schemas.profile import RawProfile, with_ids
from app.services import matching
from app.services.embeddings import cosine
from app.services.skills import covers


def make_profile():
    return with_ids(
        RawProfile.model_validate(
            {
                "name": "Ada",
                "skills": ["React", "Docker", "Postgres"],
                "experience": [{"company": "Acme", "title": "Dev", "bullets": ["Shipped features with TypeScript"]}],
            }
        )
    )


def test_cosine():
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine([0, 0], [1, 1]) == 0.0


def test_covers_uses_whole_tokens_and_aliases():
    assert covers("I use Postgres daily", "PostgreSQL")  # alias
    assert covers("deployed on k8s", "Kubernetes")  # alias
    assert not covers("a good engineer", "Go")  # not a substring match
    assert not covers("writes JavaScript", "Java")
    assert covers("writes C# services", "C#")


def test_score_is_computed_from_spec_not_from_llm():
    spec = JobSpec(must_have=["React", "Docker", "Kubernetes"], nice_to_have=["TypeScript"])
    a = matching.score_match(make_profile(), spec, similarity=0.8)
    assert a.matched_skills == ["React", "Docker", "TypeScript"]
    assert a.missing_skills == ["Kubernetes"]
    assert "Kubernetes" in a.summary and "React" in a.summary
    # 0.65 * 2/3 + 0.15 * 1 + 0.20 * 1 = 0.7833
    assert a.score == 78


def test_missing_everything_scores_low_and_no_must_haves_uses_similarity():
    low = matching.score_match(make_profile(), JobSpec(must_have=["Rust", "Haskell"]), similarity=0.3)
    assert low.score == 0 and low.matched_skills == []
    no_spec = matching.score_match(make_profile(), JobSpec(), similarity=0.8)
    assert no_spec.score == 100  # only similarity counts when the posting lists no skills


async def test_run_matching_ranks_and_reuses_specs(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    row = ProfileRow(filename="cv.pdf", cv_text="x", data=make_profile().model_dump())
    session.add(row)
    for title in ("React Developer", "Rust Engineer"):
        session.add(Job(source="t", external_id=title, dedupe_key=title, title=title, company="C", url="u"))
    session.commit()

    async def fake_embed(texts):
        return [[1.0, 0.0] if ("React" in t or "Docker" in t) else [0.0, 1.0] for t in texts]

    spec_calls = []

    async def fake_extract(job):
        spec_calls.append(job.title)
        return JobSpec(must_have=["React"] if "React" in job.title else ["Rust"])

    monkeypatch.setattr(matching, "embed", fake_embed)
    monkeypatch.setattr(matching.jobspec, "extract_spec", fake_extract)

    first = await matching.run_matching(session, row, top_n=2)
    assert first[0].score > first[1].score
    assert first[0].matched_skills == ["React"] and first[1].missing_skills == ["Rust"]
    await matching.run_matching(session, row, top_n=2)
    assert len(spec_calls) == 2  # second run re-scores for free: specs are cached
