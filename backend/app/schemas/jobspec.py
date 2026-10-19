from typing import Literal

from pydantic import BaseModel, Field


class JobSpec(BaseModel):
    """What the employer is looking for, extracted from the posting alone (no candidate data)."""

    must_have: list[str] = Field(default_factory=list)  # skills/technologies explicitly required
    nice_to_have: list[str] = Field(default_factory=list)
    level: str = ""  # e.g. "junior", "mid", "senior", "lead"
    role_signals: list[str] = Field(default_factory=list)  # e.g. ownership, mentoring, working with product
    themes: list[str] = Field(default_factory=list)  # recurring topics: performance, scale, testing, startup pace
    keywords: list[str] = Field(default_factory=list)  # the posting's own terminology
    tone: Literal["corporate", "casual", "neutral"] = "neutral"
