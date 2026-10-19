import io

from docx import Document
from pypdf import PdfReader

from ..schemas.profile import Profile, RawProfile, with_ids
from . import llm

MAX_CV_CHARS = 30_000

SYSTEM = """You convert CV text into structured JSON. Rules:
- Copy facts exactly as written. NEVER invent, infer or add skills, employers, dates, numbers or achievements.
- If a field is missing in the CV, leave it empty or null.
- Keep each experience bullet as a separate string, in the CV's original language.
- "skills" lists only skills/technologies explicitly mentioned in the CV.
Return a JSON object with keys: name, email, phone, location, summary, skills (list of strings),
experience (list of {company, title, start, end, bullets}), projects (list of {name, description, technologies}),
education (list of {institution, degree, start, end}), languages (list of strings)."""


class UnsupportedFile(ValueError):
    pass


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
    elif name.endswith(".docx"):
        doc = Document(io.BytesIO(data))
        parts = [p.text for p in doc.paragraphs]
        parts += [cell.text for table in doc.tables for row in table.rows for cell in row.cells]
        text = "\n".join(parts)
    else:
        raise UnsupportedFile("Only PDF and DOCX files are supported")
    text = text.strip()
    if not text:
        raise UnsupportedFile("No text found in the file (scanned PDFs are not supported yet)")
    return text[:MAX_CV_CHARS]


async def parse_profile(cv_text: str) -> Profile:
    raw = await llm.complete_json(SYSTEM, f"CV text:\n\n{cv_text}", RawProfile)
    return with_ids(raw)
