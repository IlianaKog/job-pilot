"""CV + cover letter tailoring for one job, with the 'no fabrication' rule enforced in code."""

import json

from ..models import Job
from ..schemas.jobspec import JobSpec
from ..schemas.profile import Profile
from ..schemas.tailor import CheckedExperience, RawTailored, TailoredCV
from . import llm
from .skills import covers
from .texts import job_text, profile_text
from .verify import check_item, source_map

SYSTEM = """You tailor a candidate's CV to one job. You get the candidate's profile and a TARGET SPEC
(what the employer wants: must-have / nice-to-have skills, level, role signals, themes, keywords, tone).

TRUTH RULES (strict, checked by code afterwards):
- Content may come ONLY from the profile. NEVER add skills, technologies, employers, dates, numbers,
  achievements or responsibilities that are not in the profile.
- Every text you write must cite the profile elements it comes from in "source_ids"
  (ids exactly as given, e.g. "exp:1:b2", "skill:react", "proj:1", "summary"). A text that merges several
  bullets cites all of them.
- Use "change": "rephrased", "reordered", "keyword_added" (a spec keyword the profile genuinely supports),
  or "unsupported" if you could not ground it. Prefer leaving things out to inventing.
- Put spec requirements the candidate does NOT show into "gaps", never into the CV text.

FREEDOM (use it, the result must clearly differ from the original CV):
- SELECT: per experience keep only the bullets most relevant to the spec; drop the rest. Feature the projects that fit.
- ORDER: most relevant bullets first; skill_ids start with the spec's must-haves the candidate really has.
- REWRITE: lead with the outcome or impact, merge or split bullets, use the posting's terminology when the
  profile shows the same thing (e.g. profile "sped up queries" + spec theme "performance" -> say performance).
- EMPHASISE: the summary should speak to the spec's level, role signals and themes, in the spec's tone.
- Write in the same language as the profile.
Return JSON:
{"summary": {text, source_ids, change},
 "skill_ids": [ordered ids of profile skills, most relevant to the job first],
 "experience": [{"exp_id": "exp:1", "bullets": [{text, source_ids, change}]}],
 "cover_letter": {text, source_ids, change},
 "gaps": [strings]}"""


def profile_for_prompt(p: Profile) -> str:
    """Compact profile with ids so the model can cite them."""
    return json.dumps(
        {
            "summary": {"id": "summary", "text": p.summary},
            "skills": [{"id": s.id, "name": s.name} for s in p.skills],
            "experience": [
                {"id": e.id, "title": e.title, "company": e.company,
                 "bullets": [{"id": b.id, "text": b.text} for b in e.bullets]}
                for e in p.experience
            ],
            "projects": [{"id": x.id, "name": x.name, "description": x.description,
                          "technologies": x.technologies} for x in p.projects],
        },
        ensure_ascii=False,
    )


def compute_gaps(spec: JobSpec, profile: Profile) -> tuple[list[str], list[str]]:
    """Spec vs profile, in code: requirements nowhere in the profile's text are gaps."""
    text = profile_text(profile)
    missing = lambda items: [i for i in items if not covers(text, i)]  # noqa: E731
    return missing(spec.must_have), missing(spec.nice_to_have)


def verify(raw: RawTailored, profile: Profile, spec: JobSpec | None = None) -> TailoredCV:
    sources = source_map(profile)
    skill_by_id = {s.id: s.name for s in profile.skills}
    kept = [i for i in raw.skill_ids if i in skill_by_id]
    dropped = [i for i in raw.skill_ids if i not in skill_by_id]
    # a skill the model left out stays in the CV after the ordered ones: we never silently remove facts
    rest = [s.id for s in profile.skills if s.id not in kept]
    exp_by_id = {e.id: e for e in profile.experience}

    experience = []
    for te in raw.experience:
        exp = exp_by_id.get(te.exp_id)
        if exp is None:
            continue  # experience that does not exist in the profile is dropped entirely
        experience.append(
            CheckedExperience(
                exp_id=exp.id, company=exp.company, title=exp.title,
                bullets=[check_item(b, profile, sources) for b in te.bullets],
            )
        )
    known_skills = {s.lower() for s in skill_by_id.values()}
    if spec is not None:
        # gaps come from comparing the spec with the profile, not from the model's say-so
        gaps, nice_gaps = compute_gaps(spec, profile)
    else:
        # a "gap" that the profile actually covers is not a gap
        gaps, nice_gaps = [g for g in raw.gaps if g.lower() not in known_skills], []
    return TailoredCV(
        summary=check_item(raw.summary, profile, sources),
        skills=[skill_by_id[i] for i in kept + rest],
        experience=experience,
        cover_letter=check_item(raw.cover_letter, profile, sources),
        gaps=gaps,
        nice_to_have_gaps=nice_gaps,
        dropped_skill_ids=dropped,
    )


async def tailor(profile: Profile, job: Job, spec: JobSpec) -> TailoredCV:
    user = (
        f"CANDIDATE PROFILE (JSON):\n{profile_for_prompt(profile)}\n\n"
        f"TARGET SPEC (JSON):\n{spec.model_dump_json()}\n\n"
        f"JOB POSTING:\n{job_text(job)[:6000]}"
    )
    raw = await llm.complete_json(SYSTEM, user, RawTailored)
    return verify(raw, profile, spec)
