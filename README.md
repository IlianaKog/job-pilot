# JobPilot

Upload your CV once. The app collects open positions from legitimate sources, scores how well each one fits you, and for the job you pick it produces a tailored CV and cover letter, **without inventing anything that is not in your profile**.

> Status: working single-user MVP, no login. Docker, Postgres and migrations are not done yet (see [What is missing](#what-is-missing)).

## User flow

1. **Upload CV** (PDF/DOCX) → an LLM turns it into a structured profile (skills, experience, projects, education).
2. **Search** (role, city or remote) → connectors collect jobs, daily via the worker or manually.
3. **Matching** → every job gets a 0–100 score with an explanation, e.g. "You match React and Docker, Kubernetes is missing".
4. **Tailor** → a new CV and cover letter for that specific posting, shown in a diff view next to the original.
5. **Tracker** → kanban: Saved → Applied → Interview → Offer.

## Architecture

```
 Browser ──▶ web (React/Vite) ──/api──▶ api (FastAPI) ──▶ DB (SQLite now, Postgres + pgvector planned)
                                          │      ▲
                                          │      └──────── worker (APScheduler, daily)
                                          ▼                    │
                                   LLM provider            connectors ──▶ Remotive · RemoteOK · Arbeitnow
                          (OpenAI-compatible: Gemini,                     Greenhouse · Lever · Adzuna
                           Groq, xAI, Ollama, …)
```

| Part | Location | Role |
|---|---|---|
| API | [backend/app/main.py](backend/app/main.py) | Endpoints: profile, searches, jobs, matching, tailoring, tracker |
| Worker | [backend/app/worker.py](backend/app/worker.py) | Runs the saved searches every day (`COLLECT_HOUR`, UTC) |
| Connectors | [backend/app/sources/](backend/app/sources/) | One file per source, common interface `fetch(client, query) -> list[JobIn]` |
| Services | [backend/app/services/](backend/app/services/) | CV parsing, embeddings, matching, job spec, tailoring, verification |
| Frontend | [web/](web/) | Profile, Jobs, Tailor (diff view), Tracker (drag-and-drop) |

### Job sources (legitimate only)

Remotive, RemoteOK (the app must keep the original URL and credit the source), Arbeitnow, public Greenhouse and Lever boards (company list in `.env`), and Adzuna (free key). There is no scraping of LinkedIn or Indeed. If one source fails, the others continue. Duplicate jobs (same company, title and location) are merged.

Only Adzuna searches by location itself, so every other source's results go through a location filter ([location.py](backend/app/services/location.py)). It knows aliases and big cities (Greece also matches "Athens" and "Αθήνα"). With "remote" ticked it also keeps remote jobs open to that place ("Worldwide", "Europe", "EMEA"). Each search remembers the jobs it found (`search_jobs` table), and the Jobs page can show one search's results or all collected jobs.

## How AI is used

This is not classic RAG: the profile is small and goes into the prompt in full, so there is nothing to retrieve. The idea behind RAG, answers grounded in specific sources, is present through citations (`source_ids`).

| Step | Technique |
|---|---|
| CV parsing | Structured extraction: JSON validated with Pydantic, with a retry if invalid. Element ids (`skill:react`, `exp:1:b2`, …) are assigned by **code**, not by the LLM. |
| Target spec | The LLM reads **only the posting** and returns JSON: must-have and nice-to-have skills, level, role signals, themes, keywords, tone. Stored per job (one call). |
| Matching | (1) Embeddings and cosine similarity shortlist the top N. (2) The spec is compared with the profile **in code**. |
| Ask about the CV | The LLM gets the profile (with ids and dates) and the raw CV text, answers only from them, says when the CV has no answer, and cites `source_ids`. Code drops unknown ids and shows each cited part's original text ([ask.py](backend/app/services/ask.py)). |
| Tailoring | The LLM receives the profile (with ids), the spec and the posting. It selects, orders and rewrites, citing `source_ids`. Code then verifies the result. |

### Match score

The LLM does not produce the score. It is a fixed formula ([matching.py](backend/app/services/matching.py)):

```
score = 65% must-have coverage + 15% nice-to-have coverage + 20% embedding similarity
```

If a posting lists no must-haves or no nice-to-haves, that weight is redistributed to the other parts. `matched_skills`, `missing_skills` and the explanation come from code, so the LLM cannot credit a skill the profile does not show. Skill matching ([skills.py](backend/app/services/skills.py)) matches whole tokens and knows aliases (`k8s` = Kubernetes), so "Go" does not match "good".

### The "no fabrication" rule

The AI may select, reorder and rephrase what is in the profile, but must not add skills, experience, numbers or employers. This is enforced in code ([verify.py](backend/app/services/verify.py)), not only in the prompt:

| Check | Result |
|---|---|
| `source_ids` do not exist in the profile | ❌ blocked |
| A number in the new text is not in the source | ❌ blocked |
| A technology-like term (capitalised, acronym, `+ # .`, digits) is not in the source | ⚠️ needs review |
| The model itself flagged it `unsupported` | ⚠️ needs review |
| All checks pass | ✅ verified |

In addition: skills and experience with unknown ids are dropped, real skills the LLM left out are not lost, and `gaps` (requirements the profile does not show) are computed by comparing the spec with the profile. In the diff view every change shows the original text it came from, and you can accept or reject it; suspicious ones start rejected.

### LLM provider

A single OpenAI-compatible client ([llm.py](backend/app/services/llm.py)) configured from `.env`. On 429/5xx errors it retries up to 3 times (waiting 2, 5 and 12 seconds) and can fall back to `LLM_FALLBACK_MODEL`. Embeddings use the same endpoint unless `EMBEDDING_BASE_URL` is set.

## Data model

`profiles` (structured CV + embedding) · `searches` · `jobs` (+ embedding) · `job_specs` (spec per job) · `matches` (score, matched/missing, explanation) · `tailored_cvs` (verified result) · `applications` (tracker stage and notes).

## API

| Endpoint | Purpose |
|---|---|
| `POST /profile/upload`, `GET /profile` | Upload a CV (PDF/DOCX, up to 5 MB) and read the profile |
| `POST /profile/ask` | Ask a question about the uploaded CV (`question`, optional `history`) |
| `POST/GET /searches`, `POST /searches/{id}/collect` | Searches and manual collection |
| `GET /jobs` | Jobs (`q`, `remote`, `limit`) |
| `POST /matches/run?top_n=`, `GET /matches?min_score=` | Run scoring and list results |
| `POST/GET /jobs/{id}/tailor` | Create and read a tailored CV |
| `GET/POST /applications`, `PATCH/DELETE /applications/{id}` | Tracker |
| `GET /health` | Liveness check |

Interactive docs: http://127.0.0.1:8000/docs

## Running with Docker

Requires Docker Desktop. Starts four containers: `db` (Postgres 16 with pgvector), `api`, `worker` and `web` (nginx).

```powershell
copy .env.example .env        # only if you have no .env yet; set LLM_API_KEY
docker compose up --build -d
```

- App: http://localhost:3000
- API docs: http://localhost:8000/docs
- Logs: `docker compose logs -f api worker`
- Stop: `docker compose down` (data stays in the `pgdata` volume; `docker compose down -v` deletes it)

In Docker the app uses Postgres, not SQLite: compose overrides `DATABASE_URL`, so the rest of `.env` applies as is. After changing `.env`, run `docker compose up -d` again so the containers are recreated with the new values.

## Running locally

Requires Python 3.12 and Node 20.

```powershell
# 1. settings (only if you have no .env yet: this overwrites an existing one)
copy .env.example .env        # set LLM_API_KEY and, optionally, ADZUNA_APP_ID/KEY

# 2. backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
cd backend
..\.venv\Scripts\python -m uvicorn app.main:app --reload

# 3. frontend (another terminal)
cd web
npm install
npm run dev                    # http://localhost:5173

# 4. worker, daily collection (optional, another terminal)
cd backend
..\.venv\Scripts\python -m app.worker
```

`.env` is read only at startup, so restart the backend after changing it. Tests: `cd backend; ..\.venv\Scripts\python -m pytest`.

### Settings (`.env`)

| Variable | Meaning |
|---|---|
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | Any OpenAI-compatible provider |
| `LLM_FALLBACK_MODEL` | Second model used when the main one answers 429/5xx |
| `EMBEDDING_MODEL`, `EMBEDDING_BASE_URL`, `EMBEDDING_API_KEY` | Embeddings (default: same endpoint as the LLM) |
| `DATABASE_URL` | Defaults to SQLite |
| `GREENHOUSE_BOARDS`, `LEVER_COMPANIES` | Companies to watch |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, `ADZUNA_COUNTRY` | Adzuna (skipped if missing) |
| `COLLECT_HOUR` | Hour (UTC) of the daily collection |

`.env` contains secrets and is in `.gitignore`.

## Testing

The automated tests (23) cover: deduplication and idempotent storage, profile ids, DOCX reading, retry on invalid JSON and on 5xx, skill matching, the score formula, the "no fabrication" check with traps (an invented Kubernetes, an invented number, an item without a source), and the tracker through real HTTP routes. **All LLM calls in the tests are fakes.** Behaviour with a real model is checked by hand.

## Known limitations

- The term check is heuristic: it does not catch false claims written in plain words (e.g. "led a team"), and for Greek text it only checks numbers and Latin-script terms. Fix: a second LLM as reviewer.
- The matching explanation is a fixed English template, not free text.
- The score weights (65/15/20) and the similarity range (0.3–0.8) are estimates not tuned on real data. The score ignores seniority (junior/senior), although the spec already extracts it.
- Scanned PDFs (images) are not supported; OCR is needed.
- Embedding comparison runs in Python over JSON. Fine for hundreds of jobs.
- Free LLM tiers have rate limits and occasional 503s, hence the retries and fallback.

## What is missing

1. **Docker**: Dockerfiles for api, worker and web, and a compose file with Postgres + pgvector.
2. **Postgres and migrations** (Alembic): SQLite with `create_all` is used now. Table changes require deleting `backend/jobpilot.db`.
3. Using job level (junior/senior) in the score.
4. Exporting the final CV to PDF/DOCX (only copy-as-text exists now).
5. Login, if the app will serve more than one person.
