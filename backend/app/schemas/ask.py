from typing import Literal

from pydantic import BaseModel, Field


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=4000)


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    history: list[Turn] = Field(default_factory=list, max_length=20)  # earlier turns, for follow-up questions


class RawAnswer(BaseModel):
    """What the LLM returns."""

    answer: str
    source_ids: list[str] = Field(default_factory=list)
    found: bool = True  # False when the CV does not contain the answer


class Source(BaseModel):
    id: str
    text: str


class AnswerOut(BaseModel):
    answer: str
    found: bool
    sources: list[Source]
