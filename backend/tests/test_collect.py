from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import Job
from app.services.collect import dedupe, store_jobs
from app.sources import JobIn


def mk(**over) -> JobIn:
    base = dict(source="a", external_id="1", title="React Developer", company="Acme", url="u", location="Remote")
    return JobIn(**{**base, **over})


def test_dedupe_keeps_longest_description():
    out = dedupe(
        [
            mk(description="short"),
            mk(source="b", external_id="2", title="react developer!", company="ACME", description="much longer"),
            mk(external_id="3", title="Go Developer"),
        ]
    )
    assert len(out) == 2
    assert next(j for j in out if "react" in j.title.lower()).description == "much longer"


def test_store_jobs_is_idempotent():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        jobs = [mk(), mk(external_id="2", title="Go Developer")]
        assert store_jobs(session, jobs) == 2
        assert store_jobs(session, jobs) == 0
        assert session.scalar(select(func.count()).select_from(Job)) == 2
