import io

import pytest
from docx import Document

from app.schemas.profile import RawProfile, with_ids
from app.services import cv, llm


def test_with_ids_assigns_stable_ids():
    raw = RawProfile.model_validate(
        {
            "name": "Ada",
            "skills": ["React", "Docker", "react"],
            "experience": [{"company": "Acme", "title": "Dev", "bullets": ["Built X", "Ran Y"]}],
        }
    )
    p = with_ids(raw)
    assert [s.id for s in p.skills] == ["skill:react", "skill:docker"]  # duplicate dropped
    assert [b.id for b in p.experience[0].bullets] == ["exp:1:b1", "exp:1:b2"]


def test_extract_text_docx():
    doc = Document()
    doc.add_paragraph("Ada Lovelace, Python developer")
    buf = io.BytesIO()
    doc.save(buf)
    assert "Python developer" in cv.extract_text("cv.docx", buf.getvalue())


def test_extract_text_rejects_other_types():
    with pytest.raises(cv.UnsupportedFile):
        cv.extract_text("cv.txt", b"hello")


@pytest.mark.asyncio
async def test_complete_json_retries_on_invalid_output(monkeypatch):
    answers = iter(["not json", '```json\n{"name": "Ada"}\n```'])

    async def fake_chat(system, user, **kw):
        return next(answers)

    monkeypatch.setattr(llm, "chat", fake_chat)
    result = await llm.complete_json("s", "u", RawProfile)
    assert result.name == "Ada"
