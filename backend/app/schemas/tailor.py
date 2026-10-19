from typing import Literal

from pydantic import BaseModel, Field

Change = Literal["rephrased", "reordered", "keyword_added", "unsupported"]
Status = Literal["verified", "needs_review", "blocked"]


# ---- what the LLM returns -------------------------------------------------

class RawItem(BaseModel):
    text: str
    source_ids: list[str] = Field(default_factory=list)
    change: Change = "rephrased"


class RawTailoredExperience(BaseModel):
    exp_id: str
    bullets: list[RawItem] = Field(default_factory=list)


class RawTailored(BaseModel):
    summary: RawItem
    skill_ids: list[str] = Field(default_factory=list)  # ordered, most relevant first
    experience: list[RawTailoredExperience] = Field(default_factory=list)
    cover_letter: RawItem
    gaps: list[str] = Field(default_factory=list)  # job requirements the profile does not show


# ---- what we store / return, after verification ---------------------------

class CheckedItem(BaseModel):
    text: str
    source_ids: list[str]
    source_texts: list[str]  # original text each change came from, for the diff view
    change: Change
    status: Status
    issues: list[str] = Field(default_factory=list)


class CheckedExperience(BaseModel):
    exp_id: str
    company: str
    title: str
    bullets: list[CheckedItem]


class TailoredCV(BaseModel):
    summary: CheckedItem
    skills: list[str]
    experience: list[CheckedExperience]
    cover_letter: CheckedItem
    gaps: list[str]  # must-have requirements the profile does not show
    nice_to_have_gaps: list[str] = Field(default_factory=list)
    dropped_skill_ids: list[str] = Field(default_factory=list)
