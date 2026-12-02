import logging
from contextlib import asynccontextmanager

from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_session, init_db
from .models import Application, Job, Match, ProfileRow, Search, SearchJob, TailoredRow
from .schemas.ask import AnswerOut, AskIn
from .schemas.profile import Profile
from .schemas.tailor import TailoredCV
from .services import ask as ask_service
from .services import cv, jobspec, matching
from .services import tailor as tailor_service
from .services.collect import collect_for_search
from .services.llm import LLMError

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="JobPilot", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class SearchIn(BaseModel):
    role: str
    location: str | None = None
    remote: bool = False
    level: str | None = None


class SearchOut(SearchIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source: str
    title: str
    company: str
    location: str
    remote: bool
    url: str
    salary: str | None
    tags: list[str]
    posted_at: str | None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/profile/upload", response_model=Profile)
async def upload_cv(file: UploadFile, session: Session = Depends(get_session)):
    data = await file.read()
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "File too large (max 5 MB)")
    try:
        text = cv.extract_text(file.filename or "", data)
        profile = await cv.parse_profile(text)
    except cv.UnsupportedFile as exc:
        raise HTTPException(400, str(exc))
    except LLMError as exc:
        raise HTTPException(502, str(exc))
    session.add(ProfileRow(filename=file.filename or "cv", cv_text=text, data=profile.model_dump()))
    session.commit()
    return profile


@app.get("/profile", response_model=Profile)
def get_profile(session: Session = Depends(get_session)):
    row = session.scalar(select(ProfileRow).order_by(ProfileRow.id.desc()))
    if not row:
        raise HTTPException(404, "No profile yet: upload a CV first")
    return Profile.model_validate(row.data)


@app.post("/profile/ask", response_model=AnswerOut)
async def ask_about_cv(body: AskIn, session: Session = Depends(get_session)):
    row = _latest_profile(session)
    try:
        return await ask_service.ask(Profile.model_validate(row.data), row.cv_text, body.question, body.history)
    except LLMError as exc:
        raise HTTPException(502, str(exc))


class MatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    job_id: int
    score: int
    similarity: float
    summary: str
    matched_skills: list[str]
    missing_skills: list[str]


def _latest_profile(session: Session) -> ProfileRow:
    row = session.scalar(select(ProfileRow).order_by(ProfileRow.id.desc()))
    if not row:
        raise HTTPException(404, "No profile yet: upload a CV first")
    return row


@app.post("/matches/run", response_model=list[MatchOut])
async def run_matches(top_n: int = 10, session: Session = Depends(get_session)):
    try:
        matches = await matching.run_matching(session, _latest_profile(session), min(max(top_n, 1), 50))
    except LLMError as exc:
        raise HTTPException(502, str(exc))
    return matches


@app.get("/matches", response_model=list[MatchOut])
def list_matches(min_score: int = 0, session: Session = Depends(get_session)):
    row = _latest_profile(session)
    stmt = (
        select(Match)
        .where(Match.profile_id == row.id, Match.score >= min_score)
        .order_by(Match.score.desc())
    )
    return session.scalars(stmt).all()


@app.post("/jobs/{job_id}/tailor", response_model=TailoredCV)
async def tailor_cv(job_id: int, session: Session = Depends(get_session)):
    row = _latest_profile(session)
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(404, "job not found")
    try:
        spec = await jobspec.get_or_create_spec(session, job)
        result = await tailor_service.tailor(Profile.model_validate(row.data), job, spec)
    except LLMError as exc:
        raise HTTPException(502, str(exc))
    existing = session.scalar(
        select(TailoredRow).where(TailoredRow.profile_id == row.id, TailoredRow.job_id == job_id)
    )
    if existing:
        existing.data = result.model_dump()
    else:
        session.add(TailoredRow(profile_id=row.id, job_id=job_id, data=result.model_dump()))
    session.commit()
    return result


@app.get("/jobs/{job_id}/tailor", response_model=TailoredCV)
def get_tailored_cv(job_id: int, session: Session = Depends(get_session)):
    row = _latest_profile(session)
    saved = session.scalar(
        select(TailoredRow).where(TailoredRow.profile_id == row.id, TailoredRow.job_id == job_id)
    )
    if not saved:
        raise HTTPException(404, "No tailored CV for this job yet")
    return TailoredCV.model_validate(saved.data)


Stage = Literal["saved", "applied", "interview", "offer"]


class ApplicationIn(BaseModel):
    job_id: int
    stage: Stage = "saved"


class ApplicationPatch(BaseModel):
    stage: Stage | None = None
    notes: str | None = None


class ApplicationOut(BaseModel):
    id: int
    stage: Stage
    notes: str
    job: JobOut


def _application_out(app_row: Application, session: Session) -> ApplicationOut:
    return ApplicationOut(
        id=app_row.id,
        stage=app_row.stage,
        notes=app_row.notes,
        job=JobOut.model_validate(session.get(Job, app_row.job_id)),
    )


@app.get("/applications", response_model=list[ApplicationOut])
def list_applications(session: Session = Depends(get_session)):
    rows = session.scalars(select(Application).order_by(Application.updated_at.desc())).all()
    return [_application_out(r, session) for r in rows]


@app.post("/applications", response_model=ApplicationOut)
def save_application(body: ApplicationIn, session: Session = Depends(get_session)):
    if not session.get(Job, body.job_id):
        raise HTTPException(404, "job not found")
    row = session.scalar(select(Application).where(Application.job_id == body.job_id))
    if row is None:
        row = Application(job_id=body.job_id, stage=body.stage)
        session.add(row)
        session.commit()
    return _application_out(row, session)


@app.patch("/applications/{app_id}", response_model=ApplicationOut)
def update_application(app_id: int, body: ApplicationPatch, session: Session = Depends(get_session)):
    row = session.get(Application, app_id)
    if not row:
        raise HTTPException(404, "application not found")
    if body.stage is not None:
        row.stage = body.stage
    if body.notes is not None:
        row.notes = body.notes
    session.commit()
    return _application_out(row, session)


@app.delete("/applications/{app_id}")
def delete_application(app_id: int, session: Session = Depends(get_session)):
    row = session.get(Application, app_id)
    if not row:
        raise HTTPException(404, "application not found")
    session.delete(row)
    session.commit()
    return {"deleted": app_id}


@app.post("/searches", response_model=SearchOut)
def create_search(body: SearchIn, session: Session = Depends(get_session)):
    search = Search(**body.model_dump())
    session.add(search)
    session.commit()
    return search


@app.get("/searches", response_model=list[SearchOut])
def list_searches(session: Session = Depends(get_session)):
    return session.scalars(select(Search).order_by(Search.id.desc())).all()


@app.post("/searches/{search_id}/collect")
async def collect_now(search_id: int, session: Session = Depends(get_session)):
    search = session.get(Search, search_id)
    if not search:
        raise HTTPException(404, "search not found")
    added, found = await collect_for_search(session, search)
    return {"added": added, "found": found}


@app.get("/jobs", response_model=list[JobOut])
def list_jobs(
    q: str | None = None,
    remote: bool | None = None,
    search_id: int | None = None,
    limit: int = 50,
    session: Session = Depends(get_session),
):
    stmt = select(Job).order_by(Job.first_seen_at.desc()).limit(min(limit, 200))
    if search_id is not None:
        stmt = stmt.join(SearchJob, SearchJob.job_id == Job.id).where(SearchJob.search_id == search_id)
    if q:
        stmt = stmt.where(Job.title.ilike(f"%{q}%"))
    if remote is not None:
        stmt = stmt.where(Job.remote == remote)
    return session.scalars(stmt).all()
