from ..models import Job
from ..schemas.profile import Profile


def profile_text(p: Profile) -> str:
    parts = [p.summary, "Skills: " + ", ".join(s.name for s in p.skills)]
    for e in p.experience:
        parts.append(f"{e.title} at {e.company}: " + " ".join(b.text for b in e.bullets))
    for pr in p.projects:
        parts.append(f"Project {pr.name}: {pr.description} ({', '.join(pr.technologies)})")
    return "\n".join(x for x in parts if x)


def job_text(j: Job) -> str:
    return f"{j.title} at {j.company}. {j.location}. Tags: {', '.join(j.tags)}\n{j.description}"
