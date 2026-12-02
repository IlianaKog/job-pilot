"""Questions about the uploaded CV, answered only from the CV.

The model gets the structured profile (with ids it must cite) and the raw CV text (for details the
parser may have left out, e.g. certifications). Cited ids are checked in code: unknown ids are dropped,
known ones are returned with their original text so the reader can check the answer.
"""

import json

from ..schemas.ask import AnswerOut, RawAnswer, Source, Turn
from ..schemas.profile import Profile
from . import llm
from .verify import source_map

SYSTEM = """You answer questions about ONE candidate's CV. The asker may be the candidate or a recruiter.

RULES:
- Use ONLY the CV PROFILE and CV TEXT below. Never use outside knowledge about the candidate, never guess.
- If the CV does not contain the answer, say so plainly and set "found": false. Do not speculate.
- You may count, sum and compare what the CV states (e.g. years from start/end dates), and say that you did.
- Cite in "source_ids" the profile ids your answer relies on (ids exactly as given, e.g. "exp:1",
  "exp:1:b2", "skill:react", "proj:1", "edu:1", "summary"). Cite nothing for facts found only in CV TEXT.
- Be concise: a direct answer first, then short supporting detail. Plain text, no markdown headings.
- Answer in the language of the question.
Return JSON: {"answer": "...", "source_ids": ["..."], "found": true|false}"""

MAX_CV_TEXT = 12000
MAX_HISTORY = 10


def profile_for_questions(p: Profile) -> str:
    """Full profile with ids and dates (tailoring's compact version leaves dates and education out)."""
    return json.dumps(
        {
            "name": p.name,
            "location": p.location,
            "summary": {"id": "summary", "text": p.summary},
            "skills": [{"id": s.id, "name": s.name} for s in p.skills],
            "experience": [
                {"id": e.id, "title": e.title, "company": e.company, "start": e.start, "end": e.end,
                 "bullets": [{"id": b.id, "text": b.text} for b in e.bullets]}
                for e in p.experience
            ],
            "projects": [{"id": x.id, "name": x.name, "description": x.description,
                          "technologies": x.technologies} for x in p.projects],
            "education": [{"id": e.id, "degree": e.degree, "institution": e.institution,
                           "start": e.start, "end": e.end} for e in p.education],
            "languages": p.languages,
        },
        ensure_ascii=False,
    )


def build_prompt(profile: Profile, cv_text: str, question: str, history: list[Turn]) -> str:
    parts = [
        f"CV PROFILE (JSON):\n{profile_for_questions(profile)}",
        f"CV TEXT:\n{cv_text[:MAX_CV_TEXT]}",
    ]
    if history:
        convo = "\n".join(f"{t.role.upper()}: {t.text}" for t in history[-MAX_HISTORY:])
        parts.append(f"EARLIER CONVERSATION:\n{convo}")
    parts.append(f"QUESTION:\n{question}")
    return "\n\n".join(parts)


def check_answer(raw: RawAnswer, profile: Profile) -> AnswerOut:
    sources = source_map(profile)
    cited = list(dict.fromkeys(i for i in raw.source_ids if i in sources))  # known ids only, no duplicates
    return AnswerOut(
        answer=raw.answer.strip(),
        found=raw.found,
        sources=[Source(id=i, text=sources[i]) for i in cited] if raw.found else [],
    )


async def ask(profile: Profile, cv_text: str, question: str, history: list[Turn]) -> AnswerOut:
    # someone is waiting on screen: fail fast instead of retrying for minutes
    raw = await llm.complete_json(
        SYSTEM, build_prompt(profile, cv_text, question, history), RawAnswer, retries=1, fast=True
    )
    return check_answer(raw, profile)
