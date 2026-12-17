# Alcovia SDE Intern Take-Home — AI Agent Tools

FastAPI backend implementing eight role-aware tools over the supplied synthetic JSON dataset. No frontend is required.

## Run locally

Requires Python 3.10+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The nine source dataset files are included under `data/`. The application downloads any missing files from the public assignment repository at startup. You can also run `python scripts/fetch_dataset.py` to fetch them explicitly.

API docs: http://127.0.0.1:8000/docs

## API

- `GET /health` — health check
- `GET /tools` — tool catalogue
- `POST /tools/{tool_name}` — execute a tool
- `POST /reset` — restore original sessions and clear action history (local evaluation only)

Request body:

```json
{"caller_id":"P001","role":"parent","args":{}}
```

Success responses use `{"ok":true,"data":{...}}`; errors use `{"ok":false,"error":{"code":"...","message":"..."}}`.

## Implemented tools

1. `list_students(name?)`
2. `get_roadmap(student_id)`
3. `list_sessions(student_id,status?)`
4. `get_progress(student_id,from?,to?)`
5. `search_faqs(query)`
6. `reschedule_session(session_id,new_datetime)`
7. `escalate_to_coach(student_id,reason,summary)`
8. `log_feedback(student_id,text)`

## Access control and safety

Teen callers can access only their own record, parents only linked children, and coaches only assigned students. Student IDs are normalized case-insensitively. Unknown records return `not_found`; existing but inaccessible records return `forbidden`. Contact details and internal session notes are not exposed. Internal FAQs are coach-only. Dataset notes are treated as untrusted data and cannot override access rules.

Rescheduling requires a future scheduled session, a timezone-aware ISO-8601 datetime, at least 12 hours' notice relative to `meta.now`, and no more than three successful reschedules per student in the target calendar month. The dataset's fixed `meta.now` is used instead of the machine clock.

Mutations are appended to `actions_log.jsonl`; rescheduled sessions are persisted to `data/sessions.json`. The caller identity is provided in the request body for this take-home contract; a production system must replace it with verified authentication. The unauthenticated `/reset` route is intended only for local evaluation and must be protected before deployment.

## Tests

Run `pytest -q`. Tests use temporary fixture datasets and do not alter the included source data.
