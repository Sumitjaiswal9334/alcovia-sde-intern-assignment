# Alcovia SDE Intern Take-Home — Agent Tools

A FastAPI service exposing the eight requested tools over Alcovia's synthetic JSON data. No UI or model integration is included.

## Run

Python 3.10+:

```bash
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The nine original JSON files are included in `data/`; missing files are fetched automatically on first start. API docs: http://127.0.0.1:8000/docs. Run tests with `pytest -q`.

## API

- `POST /tools/{tool_name}` with `{"caller_id":"P001","role":"parent","args":{}}`
- `GET /tools` returns names, model-facing descriptions and JSON Schemas for arguments.
- `POST /reset` restores the original dataset and clears `actions_log.jsonl`.

Responses retain the required envelope: `{"ok":true,"data":{...}}` or `{"ok":false,"error":{"code":"...","message":"..."}}`. Error codes used are `forbidden`, `not_found`, and `invalid_request`; `needs_clarification` is reserved for cases where the caller's intent genuinely cannot be determined.

## Tools and safeguards

Implements `list_students`, `get_roadmap`, `list_sessions`, `get_progress`, `search_faqs`, `reschedule_session`, `escalate_to_coach`, and `log_feedback`. Authorization is enforced in code: teens see themselves, parents see linked children, and coaches see assigned students. Unknown students return `not_found`; existing but inaccessible students return `forbidden`. Contact details and `internal_note` are never returned; internal FAQs are coach-only.

Mutations append JSONL actions. Rescheduling also persists the changed session so later calls observe it. It requires a future `scheduled` session, a timezone-aware ISO-8601 time at least 12 hours after `meta.now`, and no more than three successful reschedules for the student in the target month. All time-dependent rules use `meta.now`, never the machine clock.

## Data observations and decisions

- The dataset is synthetic. ST015 has no roadmap, so the tool returns `not_found` rather than inventing one.
- S006 has a past start time despite a stale `scheduled` status; it is not treated as upcoming or reschedulable.
- S057 is duplicated; sessions are deduplicated by `session_id`.
- Progress dates use both ISO and `DD/MM/YYYY`; both are normalized for inclusive filtering and chronological sorting.
- Duplicate FAQ questions exist; the latest `updated_at` entry wins. F020/F021 are internal and are hidden from teens and parents.
- The caller identity is supplied in the request body as specified by the take-home contract. A production service must derive it from verified authentication. `/reset` is intentionally unauthenticated for local evaluation and must not be exposed publicly.

## Tests

`pytest -q` runs the included isolated-fixture tests. They cover access boundaries, missing records, privacy filtering, duplicate sessions, mixed date formats, FAQ policy recency, rescheduling persistence/validation, action logging and reset behaviour.
