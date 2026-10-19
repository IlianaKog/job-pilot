"""Structured CV profile.

The LLM returns a `RawProfile` (no ids). Ids are assigned in code by `with_ids`, so they are
deterministic and later changes in the tailored CV can point back to `source_ids`.
"""

from pydantic import BaseModel, Field


class RawExperience(BaseModel):
    company: str
    title: str
    start: str | None = None
    end: str | None = None
    bullets: list[str] = Field(default_factory=list)


class RawProject(BaseModel):
    name: str
    description: str = ""
    technologies: list[str] = Field(default_factory=list)


class RawEducation(BaseModel):
    institution: str
    degree: str = ""
    start: str | None = None
    end: str | None = None


class RawProfile(BaseModel):
    name: str = ""
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    summary: str = ""
    skills: list[str] = Field(default_factory=list)
    experience: list[RawExperience] = Field(default_factory=list)
    projects: list[RawProject] = Field(default_factory=list)
    education: list[RawEducation] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)


class Skill(BaseModel):
    id: str
    name: str


class Bullet(BaseModel):
    id: str
    text: str


class Experience(BaseModel):
    id: str
    company: str
    title: str
    start: str | None
    end: str | None
    bullets: list[Bullet]


class Project(BaseModel):
    id: str
    name: str
    description: str
    technologies: list[str]


class Education(BaseModel):
    id: str
    institution: str
    degree: str
    start: str | None
    end: str | None


class Profile(BaseModel):
    name: str
    email: str | None
    phone: str | None
    location: str | None
    summary: str
    skills: list[Skill]
    experience: list[Experience]
    projects: list[Project]
    education: list[Education]
    languages: list[str]


def _slug(text: str) -> str:
    return "".join(c if c.isalnum() else "-" for c in text.lower()).strip("-") or "x"


def with_ids(raw: RawProfile) -> Profile:
    """Assign stable ids: skill:<slug>, exp:<n>, exp:<n>:b<m>, proj:<n>, edu:<n>."""
    skills: list[Skill] = []
    seen: set[str] = set()
    for s in raw.skills:
        sid = f"skill:{_slug(s)}"
        if sid not in seen:
            seen.add(sid)
            skills.append(Skill(id=sid, name=s.strip()))
    return Profile(
        name=raw.name,
        email=raw.email,
        phone=raw.phone,
        location=raw.location,
        summary=raw.summary,
        skills=skills,
        experience=[
            Experience(
                id=f"exp:{i}",
                company=e.company,
                title=e.title,
                start=e.start,
                end=e.end,
                bullets=[Bullet(id=f"exp:{i}:b{j}", text=b) for j, b in enumerate(e.bullets, 1)],
            )
            for i, e in enumerate(raw.experience, 1)
        ],
        projects=[
            Project(id=f"proj:{i}", name=p.name, description=p.description, technologies=p.technologies)
            for i, p in enumerate(raw.projects, 1)
        ],
        education=[
            Education(id=f"edu:{i}", institution=e.institution, degree=e.degree, start=e.start, end=e.end)
            for i, e in enumerate(raw.education, 1)
        ],
        languages=raw.languages,
    )
