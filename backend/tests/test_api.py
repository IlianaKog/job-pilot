import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_session
from app.main import app
from app.models import Job


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as s:
        s.add(Job(source="t", external_id="1", dedupe_key="k", title="Dev", company="C", url="u"))
        s.commit()

    def override():
        with Session() as s:
            yield s

    app.dependency_overrides[get_session] = override
    yield TestClient(app)  # no `with`: skip lifespan so init_db does not touch the real database
    app.dependency_overrides.clear()


def test_tracker_flow(client):
    saved = client.post("/applications", json={"job_id": 1}).json()
    assert saved["stage"] == "saved" and saved["job"]["title"] == "Dev"
    # saving twice does not create a duplicate card
    assert client.post("/applications", json={"job_id": 1}).json()["id"] == saved["id"]
    moved = client.patch(f"/applications/{saved['id']}", json={"stage": "interview", "notes": "call Mon"}).json()
    assert moved["stage"] == "interview" and moved["notes"] == "call Mon"
    assert len(client.get("/applications").json()) == 1
    assert client.patch(f"/applications/{saved['id']}", json={"stage": "nope"}).status_code == 422
    client.delete(f"/applications/{saved['id']}")
    assert client.get("/applications").json() == []


def test_unknown_job_and_missing_profile(client):
    assert client.post("/applications", json={"job_id": 99}).status_code == 404
    assert client.get("/profile").status_code == 404
