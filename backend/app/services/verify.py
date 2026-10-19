"""'No fabrication' checks, done in code so they do not depend on the LLM behaving.

A tailored text may only rephrase or emphasise what is in the profile:
- every source_id must exist in the profile (otherwise the item is blocked);
- numbers in the text must appear in the cited sources (otherwise blocked);
- technology-like terms in the text must appear in the cited sources (otherwise needs_review).
"""

import re

from ..schemas.profile import Profile
from ..schemas.tailor import CheckedItem, RawItem

_TOKEN = re.compile(r"[A-Za-z][A-Za-z0-9+#.\-]*[A-Za-z0-9+#]|[A-Za-z]")
_NUMBER = re.compile(r"\d[\d.,]*")


def source_map(p: Profile) -> dict[str, str]:
    """id -> original text, for every citable element of the profile."""
    m: dict[str, str] = {"summary": p.summary}
    for s in p.skills:
        m[s.id] = s.name
    for e in p.experience:
        m[e.id] = f"{e.title} {e.company}"
        for b in e.bullets:
            m[b.id] = b.text
    for pr in p.projects:
        m[pr.id] = f"{pr.name} {pr.description} {' '.join(pr.technologies)}"
    for ed in p.education:
        m[ed.id] = f"{ed.degree} {ed.institution}"
    return m


def _numbers(text: str) -> set[str]:
    return {n.rstrip(".,") for n in _NUMBER.findall(text)}


def _terms(text: str) -> set[str]:
    """Technology-like tokens: mid-sentence capitalised words, ALLCAPS, or containing digits/+/#/. ."""
    terms: set[str] = set()
    for m in _TOKEN.finditer(text):
        tok = m.group()
        before = text[: m.start()].rstrip()
        sentence_start = not before or before[-1] in ".!?:\n"
        tech_shape = any(c.isdigit() or c in "+#." for c in tok) or (len(tok) > 1 and tok.isupper())
        if tech_shape or (tok[0].isupper() and not sentence_start):
            terms.add(tok.lower().rstrip("."))
    return terms


def check_item(item: RawItem, profile: Profile, sources: dict[str, str] | None = None) -> CheckedItem:
    sources = sources or source_map(profile)
    issues: list[str] = []
    valid_ids = [s for s in item.source_ids if s in sources]
    bad_ids = [s for s in item.source_ids if s not in sources]
    source_texts = [sources[s] for s in valid_ids]
    haystack = " ".join(source_texts).lower()
    status = "verified"

    if bad_ids:
        issues.append(f"unknown source ids: {', '.join(bad_ids)}")
    if not valid_ids:
        issues.append("no valid source in the original profile")
        status = "blocked"
    else:
        extra_numbers = sorted(n for n in _numbers(item.text) if n not in haystack)
        if extra_numbers:
            issues.append(f"numbers not found in the source: {', '.join(extra_numbers)}")
            status = "blocked"
        extra_terms = sorted(t for t in _terms(item.text) if t not in haystack)
        if extra_terms:
            issues.append(f"terms not found in the source: {', '.join(extra_terms)}")
            if status == "verified":
                status = "needs_review"
        if item.change == "unsupported":
            issues.append("the model itself flagged this as unsupported")
            if status == "verified":
                status = "needs_review"

    return CheckedItem(
        text=item.text,
        source_ids=valid_ids,
        source_texts=source_texts,
        change=item.change,
        status=status,
        issues=issues,
    )
