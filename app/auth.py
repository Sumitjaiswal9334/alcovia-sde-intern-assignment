from .errors import fail

VALID_ROLES = {"teen", "parent", "coach"}

def normalize_id(value: str) -> str:
    return value.strip().upper()

def authenticate(store, caller_id: str, role: str):
    if role not in VALID_ROLES:
        fail("invalid_request", "role must be one of: teen, parent, coach")
    cid = normalize_id(caller_id)
    if not cid:
        fail("invalid_request", "caller_id is required")
    records = {"teen": ("students", "student_id"), "parent": ("parents", "parent_id"), "coach": ("coaches", "coach_id")}
    table, key = records[role]
    if not any(normalize_id(x[key]) == cid for x in store.rows(table)):
        fail("forbidden", f"Caller is not a recognised {role} account")
    return cid

def student_for(store, student_id: str):
    sid = normalize_id(student_id)
    return next((s for s in store.rows("students") if normalize_id(s["student_id"]) == sid), None)

def authorize_student(store, caller_id: str, role: str, student_id: str):
    student = student_for(store, student_id)
    if student is None:
        fail("not_found", "Student not found")
    cid = normalize_id(caller_id)
    if role == "teen":
        allowed = normalize_id(student["student_id"]) == cid
    elif role == "parent":
        parent = next((p for p in store.rows("parents") if normalize_id(p["parent_id"]) == cid), None)
        allowed = bool(parent and normalize_id(student["student_id"]) in {normalize_id(x) for x in parent["student_ids"]})
    else:
        coach = next((c for c in store.rows("coaches") if normalize_id(c["coach_id"]) == cid), None)
        allowed = bool(coach and normalize_id(student["student_id"]) in {normalize_id(x) for x in coach["student_ids"]})
    if not allowed:
        fail("forbidden", "You do not have access to this student's records")
    return student

def visible_students(store, caller_id: str, role: str):
    cid = normalize_id(caller_id)
    if role == "teen":
        ids = {cid}
    elif role == "parent":
        p = next(p for p in store.rows("parents") if normalize_id(p["parent_id"]) == cid)
        ids = {normalize_id(x) for x in p["student_ids"]}
    else:
        c = next(c for c in store.rows("coaches") if normalize_id(c["coach_id"]) == cid)
        ids = {normalize_id(x) for x in c["student_ids"]}
    return [s for s in store.rows("students") if normalize_id(s["student_id"]) in ids]
