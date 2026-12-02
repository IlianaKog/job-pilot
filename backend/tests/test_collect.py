from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import Job, Search, SearchJob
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


def test_store_jobs_links_jobs_to_search():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        first, second = Search(role="react"), Search(role="go")
        session.add_all([first, second])
        session.commit()
        assert store_jobs(session, [mk()], first) == 1
        # an existing job found by another search is linked to it too, without a duplicate job row
        assert store_jobs(session, [mk(), mk(external_id="2", title="Go Developer")], second) == 1
        assert store_jobs(session, [mk()], second) == 0
        links = session.execute(select(SearchJob.search_id, SearchJob.job_id).order_by(SearchJob.id)).all()
        assert [tuple(l) for l in links] == [(first.id, 1), (second.id, 1), (second.id, 2)]
