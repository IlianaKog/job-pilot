from app.schemas.ask import RawAnswer, Turn
from app.schemas.profile import RawProfile, with_ids
from app.services import ask as ask_module
from app.services.ask import build_prompt, check_answer


def profile():
    return with_ids(
        RawProfile.model_validate(
            {
                "name": "Ada",
                "summary": "Backend developer",
                "skills": ["Python", "Docker"],
                "experience": [
                    {"company": "Acme", "title": "Developer", "start": "2019", "end": "2023",
                     "bullets": ["Deployed services with Docker"]}
                ],
                "education": [{"institution": "NTUA", "degree": "MEng"}],
                "languages": ["Greek", "English"],
            }
        )
    )


def test_unknown_source_ids_are_dropped_and_known_ones_show_original_text():
    raw = RawAnswer(answer="Yes, at Acme.", source_ids=["exp:1:b1", "exp:9", "skill:docker", "exp:1:b1"])
    out = check_answer(raw, profile())
    assert [(s.id, s.text) for s in out.sources] == [
        ("exp:1:b1", "Deployed services with Docker"),
        ("skill:docker", "Docker"),
    ]


def test_not_found_answer_cites_nothing():
    out = check_answer(RawAnswer(answer="The CV does not say.", source_ids=["skill:python"], found=False), profile())
    assert out.found is False and out.sources == []


def test_prompt_has_dates_education_cv_text_and_recent_history_only():
    history = [Turn(role="user", text=f"q{i}") for i in range(15)]
    prompt = build_prompt(profile(), "RAW CV TEXT", "How long at Acme?", history)
    assert '"start": "2019"' in prompt and "NTUA" in prompt and "Greek" in prompt
    assert "RAW CV TEXT" in prompt and prompt.endswith("QUESTION:\nHow long at Acme?")
    assert "USER: q14" in prompt and "USER: q4\n" not in prompt  # only the last 10 turns


async def test_ask_validates_the_model_answer(monkeypatch):
    async def fake_complete_json(system, user, schema, **kw):
        assert "ONLY the CV" in system
        return RawAnswer(answer="Python and Docker.", source_ids=["skill:python", "skill:go"])

    monkeypatch.setattr(ask_module.llm, "complete_json", fake_complete_json)
    out = await ask_module.ask(profile(), "", "Skills?", [])
    assert out.answer == "Python and Docker." and [s.id for s in out.sources] == ["skill:python"]
