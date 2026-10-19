from app.models import Job
from app.schemas.jobspec import JobSpec
from app.schemas.profile import RawProfile, with_ids
from app.schemas.tailor import RawItem, RawTailored
from app.services import tailor as tailor_module
from app.services.tailor import verify
from app.services.verify import check_item


def profile():
    return with_ids(
        RawProfile.model_validate(
            {
                "name": "Ada",
                "summary": "Backend developer",
                "skills": ["Python", "Docker", "React"],
                "experience": [
                    {
                        "company": "Acme",
                        "title": "Developer",
                        "bullets": ["Built REST APIs in Python serving 10000 requests per day", "Deployed with Docker"],
                    }
                ],
            }
        )
    )


def test_gaps_come_from_spec_vs_profile_not_from_the_model():
    spec = JobSpec(must_have=["Python", "Kubernetes"], nice_to_have=["Terraform", "Docker"])
    raw = RawTailored(
        summary=RawItem(text="Backend developer", source_ids=["summary"]),
        cover_letter=RawItem(text="Backend developer", source_ids=["summary"]),
        gaps=["something the model made up"],
    )
    out = verify(raw, profile(), spec)
    assert out.gaps == ["Kubernetes"]
    assert out.nice_to_have_gaps == ["Terraform"]


async def test_tailor_prompt_contains_spec_and_result_is_verified(monkeypatch):
    seen = {}

    async def fake_complete_json(system, user, schema, **kw):
        seen["user"] = user
        return RawTailored(
            summary=RawItem(text="Backend developer", source_ids=["summary"]),
            cover_letter=RawItem(text="I know Kubernetes well", source_ids=["summary"], change="keyword_added"),
        )

    monkeypatch.setattr(tailor_module.llm, "complete_json", fake_complete_json)
    job = Job(source="t", external_id="1", dedupe_key="k", title="Dev", company="C", url="u", description="d", tags=[])
    out = await tailor_module.tailor(profile(), job, JobSpec(must_have=["Kubernetes"]))
    assert "Kubernetes" in seen["user"] and "TARGET SPEC" in seen["user"]
    assert out.cover_letter.status == "needs_review"  # the invented skill is still caught, spec or not


def test_faithful_rephrase_is_verified():
    item = RawItem(text="Designed Python REST APIs handling 10000 requests per day", source_ids=["exp:1:b1"])
    out = check_item(item, profile())
    assert out.status == "verified"
    assert out.source_texts == ["Built REST APIs in Python serving 10000 requests per day"]


def test_invented_technology_needs_review():
    # trap: the job wants Kubernetes, the profile never mentions it
    item = RawItem(text="Deployed services with Docker and Kubernetes", source_ids=["exp:1:b2"], change="keyword_added")
    out = check_item(item, profile())
    assert out.status == "needs_review"
    assert "kubernetes" in out.issues[0]


def test_invented_number_is_blocked():
    item = RawItem(text="Built Python APIs serving 5000000 requests per day", source_ids=["exp:1:b1"])
    assert check_item(item, profile()).status == "blocked"


def test_missing_or_fake_source_is_blocked():
    assert check_item(RawItem(text="Led a team of engineers"), profile()).status == "blocked"
    assert check_item(RawItem(text="Led a team", source_ids=["exp:9:b9"]), profile()).status == "blocked"


def test_verify_drops_unknown_skills_and_experience_and_keeps_all_real_skills():
    raw = RawTailored(
        summary=RawItem(text="Backend developer", source_ids=["summary"]),
        skill_ids=["skill:docker", "skill:kubernetes"],
        experience=[{"exp_id": "exp:7", "bullets": []}],
        cover_letter=RawItem(text="Backend developer with Python", source_ids=["summary", "skill:python"]),
        gaps=["Kubernetes", "Python"],
    )
    out = verify(raw, profile())
    assert out.skills == ["Docker", "Python", "React"]  # kubernetes never enters; omitted real skills stay
    assert out.dropped_skill_ids == ["skill:kubernetes"]
    assert out.experience == []
    assert out.gaps == ["Kubernetes"]  # Python is covered by the profile, so not a gap
