import re
from datetime import datetime, date, timedelta
from difflib import SequenceMatcher
from .auth import authorize_student, visible_students, normalize_id
from .errors import fail

REASONS = {"mentor_change", "schedule_conflict", "academic_support", "wellbeing", "other"}

def now(store):
    return datetime.fromisoformat(store.rows("meta")["now"])

def parse_dt(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, TypeError, AttributeError):
        fail("invalid_request", "new_datetime must be a valid ISO-8601 datetime")
    if dt.tzinfo is None:
        fail("invalid_request", "new_datetime must include a timezone offset")
    return dt

def parse_date(value):
    try:
        if re.fullmatch(r"\d{2}/\d{2}/\d{4}", value):
            return datetime.strptime(value, "%d/%m/%Y").date()
        return date.fromisoformat(value)
    except (ValueError, TypeError):
        fail("invalid_request", "Dates must use YYYY-MM-DD or DD/MM/YYYY")

def tool_list():
    # JSON Schema is explicit so an LLM/tool router can validate arguments
    # without inferring types or required fields from prose.
    def schema(properties, required):
        return {
            "type": "object",
            "properties": properties,
            "required": required,
            "additionalProperties": False
        }

    string = {"type": "string"}
    return [
        {
            "name": "list_students",
            "description": "List only students this caller may act for: a teen sees themselves, a parent sees linked children, and a coach sees assigned students. Optionally filter by a case-insensitive name substring.",
            "parameters": schema({"name": {**string, "description": "Optional case-insensitive name substring."}}, [])
        },
        {
            "name": "get_roadmap",
            "description": "Return the goals and milestones for a student the caller is authorised to access. Returns not_found when the student has no roadmap.",
            "parameters": schema({"student_id": {**string, "description": "Student identifier."}}, ["student_id"])
        },
        {
            "name": "list_sessions",
            "description": "List sessions for an authorised student, sorted by start time ascending. upcoming includes only future scheduled sessions; past includes sessions whose start is not after meta.now; omit status to return all sessions. Internal notes are never returned.",
            "parameters": schema({
                "student_id": {**string, "description": "Student identifier."},
                "status": {**string, "enum": ["upcoming", "past"], "description": "Optional session filter."}
            }, ["student_id"])
        },
        {
            "name": "get_progress",
            "description": "Return progress entries for an authorised student. from and to are optional inclusive date bounds in YYYY-MM-DD format.",
            "parameters": schema({
                "student_id": {**string, "description": "Student identifier."},
                "from": {**string, "description": "Optional inclusive start date (YYYY-MM-DD)."},
                "to": {**string, "description": "Optional inclusive end date (YYYY-MM-DD)."}
            }, ["student_id"])
        },
        {
            "name": "search_faqs",
            "description": "Find relevant FAQ answers. Internal FAQs are visible only to callers with the coach role; when duplicate questions exist, the latest updated policy is authoritative.",
            "parameters": schema({"query": {**string, "minLength": 1, "description": "Question or keywords to search."}}, ["query"])
        },
        {
            "name": "reschedule_session",
            "description": "Move a future scheduled session belonging to an authorised student. new_datetime must be timezone-aware ISO-8601, at least 12 hours after meta.now. A student may successfully reschedule at most three sessions in the target calendar month.",
            "parameters": schema({
                "session_id": {**string, "description": "Session identifier."},
                "new_datetime": {**string, "format": "date-time", "description": "New timezone-aware ISO-8601 start datetime."}
            }, ["session_id", "new_datetime"])
        },
        {
            "name": "escalate_to_coach",
            "description": "Create an action-log task for the assigned coach of an authorised student. This does not send a message or notify anyone.",
            "parameters": schema({
                "student_id": {**string, "description": "Student identifier."},
                "reason": {**string, "description": "Escalation reason."},
                "summary": {**string, "description": "Context for the assigned coach."}
            }, ["student_id", "reason", "summary"])
        },
        {
            "name": "log_feedback",
            "description": "Append feedback or a complaint to the action log for a student the caller is authorised to access. This does not send a message.",
            "parameters": schema({
                "student_id": {**string, "description": "Student identifier."},
                "text": {**string, "minLength": 1, "description": "Feedback text."}
            }, ["student_id", "text"])
        }
    ]

def list_students(store, caller_id, role, args):
    q = str(args.get("name", "")).strip().casefold()
    rows = visible_students(store, caller_id, role)
    rows = [s for s in rows if q in s["name"].strip().casefold()] if q else rows
    return {"students": [{k: s[k] for k in ("student_id", "name", "grade", "coach_id", "status")} for s in sorted(rows, key=lambda x: x["name"].strip().casefold())]}

def get_roadmap(store, caller_id, role, args):
    s = authorize_student(store, caller_id, role, args.get("student_id", ""))
    row = next((r for r in store.rows("roadmaps") if normalize_id(r["student_id"]) == normalize_id(s["student_id"])), None)
    if row is None: fail("not_found", "Roadmap not found for this student")
    return row

def list_sessions(store, caller_id, role, args):
    s = authorize_student(store, caller_id, role, args.get("student_id", ""))
    status = args.get("status")
    if status not in (None, "upcoming", "past"): fail("invalid_request", "status must be upcoming or past")
    current, unique = now(store), {}
    for row in store.rows("sessions"):
        if normalize_id(row["student_id"]) == normalize_id(s["student_id"]):
            unique.setdefault(row["session_id"], row)
    out = []
    for row in unique.values():
        start = parse_dt(row["start"]); future = start > current
        if status == "upcoming" and not (future and row["status"] == "scheduled"): continue
        if status == "past" and future: continue
        out.append({"session_id": row["session_id"], "student_id": row["student_id"], "type": row["type"], "mentor_name": row["mentor_name"], "start": row["start"], "duration_min": row["duration_min"], "status": row["status"], "summary": row.get("summary_for_family") if not future else None})
    out.sort(key=lambda x: parse_dt(x["start"]))
    return {"sessions": out}

def get_progress(store, caller_id, role, args):
    s = authorize_student(store, caller_id, role, args.get("student_id", ""))
    start = parse_date(args["from"]) if args.get("from") else None
    end = parse_date(args["to"]) if args.get("to") else None
    if start and end and start > end: fail("invalid_request", "from must be on or before to")
    out = []
    for row in store.rows("progress_logs"):
        if normalize_id(row["student_id"]) != normalize_id(s["student_id"]): continue
        d = parse_date(row["date"])
        if start and d < start or end and d > end: continue
        out.append({"log_id": row["log_id"], "student_id": row["student_id"], "date": d.isoformat(), "text": row["text"]})
    out.sort(key=lambda x: (x["date"], x["log_id"]))
    return {"entries": out}

def search_faqs(store, caller_id, role, args):
    query = str(args.get("query", "")).strip()
    if not query: fail("invalid_request", "query is required")
    terms = set(re.findall(r"[a-z0-9]+", query.casefold())); grouped = {}
    for faq in store.rows("faqs"):
        if faq.get("audience") == "internal" and role != "coach": continue
        q = faq["question"].strip().casefold()
        words = set(re.findall(r"[a-z0-9]+", (faq["question"] + " " + faq["answer"] + " " + faq.get("category", "")).casefold()))
        score = .75 * len(terms & words) / max(1, len(terms)) + .25 * SequenceMatcher(None, query.casefold(), q).ratio()
        if score <= .08: continue
        prev = grouped.get(q)
        if prev is None or faq.get("updated_at", "") > prev[1].get("updated_at", ""):
            grouped[q] = (score, faq)
    ranked = sorted(grouped.values(), key=lambda x: (x[0], x[1].get("updated_at", "")), reverse=True)
    return {"results": [{"faq_id": f["faq_id"], "question": f["question"], "answer": f["answer"], "updated_at": f["updated_at"]} for _, f in ranked[:5]]}

def reschedule_session(store, caller_id, role, args):
    sid = str(args.get("session_id", "")).strip()
    session = next((x for x in store.rows("sessions") if x["session_id"].casefold() == sid.casefold()), None)
    if session is None: fail("not_found", "Session not found")
    student = authorize_student(store, caller_id, role, session["student_id"])
    current, old = now(store), parse_dt(session["start"])
    if session["status"] != "scheduled" or old <= current: fail("invalid_request", "Only future scheduled sessions can be rescheduled")
    target = parse_dt(args.get("new_datetime"))
    if target <= current + timedelta(hours=12): fail("invalid_request", "Rescheduling requires at least 12 hours' notice")
    month = target.strftime("%Y-%m")
    count = sum(1 for a in store.actions() if a.get("action") == "reschedule_session" and normalize_id(a.get("student_id", "")) == normalize_id(student["student_id"]) and a.get("new_datetime", "").startswith(month))
    if count >= 3: fail("invalid_request", "A student may reschedule at most 3 sessions per calendar month")
    session["start"] = target.isoformat(); store.save("sessions")
    store.append_action({"action": "reschedule_session", "session_id": sid, "student_id": student["student_id"], "old_datetime": old.isoformat(), "new_datetime": target.isoformat(), "caller_id": caller_id, "role": role, "at": current.isoformat()})
    return {"session": {"session_id": session["session_id"], "student_id": session["student_id"], "type": session["type"], "mentor_name": session["mentor_name"], "start": session["start"], "duration_min": session["duration_min"], "status": session["status"], "summary": None}}

def escalate_to_coach(store, caller_id, role, args):
    s = authorize_student(store, caller_id, role, args.get("student_id", ""))
    reason, summary = str(args.get("reason", "")).strip(), str(args.get("summary", "")).strip()
    if not reason or not summary: fail("invalid_request", "reason and summary are required")
    if len(summary) > 2000: fail("invalid_request", "summary must be 2000 characters or fewer")
    if reason not in REASONS: fail("invalid_request", "reason must be one of: " + ", ".join(sorted(REASONS)))
    task = {"task_id": f"T-{sum(a.get('action') == 'escalate_to_coach' for a in store.actions()) + 1:04d}", "student_id": s["student_id"], "coach_id": s["coach_id"], "reason": reason}
    store.append_action({"action": "escalate_to_coach", **task, "summary": summary, "caller_id": caller_id, "role": role, "at": now(store).isoformat()})
    return {"task": task}

def log_feedback(store, caller_id, role, args):
    s = authorize_student(store, caller_id, role, args.get("student_id", ""))
    value = str(args.get("text", "")).strip()
    if not value or len(value) > 2000: fail("invalid_request", "text is required and must be 2000 characters or fewer")
    fid = f"FB-{sum(a.get('action') == 'log_feedback' for a in store.actions()) + 1:04d}"
    store.append_action({"action": "log_feedback", "feedback_id": fid, "student_id": s["student_id"], "text": value, "caller_id": caller_id, "role": role, "at": now(store).isoformat()})
    return {"feedback": {"feedback_id": fid, "student_id": s["student_id"]}}

HANDLERS = {"list_students": list_students, "get_roadmap": get_roadmap, "list_sessions": list_sessions, "get_progress": get_progress, "search_faqs": search_faqs, "reschedule_session": reschedule_session, "escalate_to_coach": escalate_to_coach, "log_feedback": log_feedback}
