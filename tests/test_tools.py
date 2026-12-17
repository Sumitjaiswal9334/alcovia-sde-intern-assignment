import pytest
from app.tools import HANDLERS
from app.errors import ToolError

def call(store, tool, caller, role, args):
    return HANDLERS[tool](store, caller, role, args)

def err(code, fn):
    with pytest.raises(ToolError) as exc:
        fn()
    assert exc.value.code == code

def test_list_students_is_scoped_and_hides_contacts(store):
    rows = call(store,"list_students","P001","parent",{})["students"]
    assert [x["student_id"] for x in rows] == ["ST001"]
    assert "phone" not in rows[0]

def test_student_access_denied_and_unknown(store):
    err("forbidden", lambda: call(store,"get_roadmap","P001","parent",{"student_id":"ST002"}))
    err("not_found", lambda: call(store,"get_roadmap","P001","parent",{"student_id":"ST404"}))

def test_missing_roadmap(store):
    err("not_found", lambda: call(store,"get_roadmap","P002","parent",{"student_id":"ST002"}))

def test_sessions_deduplicate_and_hide_internal_note(store):
    rows = call(store,"list_sessions","ST001","teen",{"student_id":"ST001","status":"upcoming"})["sessions"]
    assert len(rows) == 1 and rows[0]["summary"] is None
    assert "internal_note" not in rows[0]

def test_progress_dates_normalize(store):
    rows = call(store,"get_progress","ST001","teen",{"student_id":"st001","from":"2026-12-17","to":"2026-12-17"})["entries"]
    assert rows[0]["date"] == "2026-12-17"

def test_faq_latest_policy_and_audience_filter(store):
    rows = call(store,"search_faqs","ST001","teen",{"query":"reschedule session"})["results"]
    assert rows[0]["faq_id"] == "F1"
    assert all(x["faq_id"] != "F3" for x in rows)

def test_reschedule_persists(store):
    result = call(store,"reschedule_session","P001","parent",{"session_id":"S001","new_datetime":"2026-12-28T17:30:00+05:30"})
    assert result["session"]["start"] == "2026-12-28T17:30:00+05:30"
    assert store.rows("sessions")[0]["start"] == result["session"]["start"]
    assert len(store.actions()) == 1

def test_reschedule_rejects_naive_datetime(store):
    err("invalid_request", lambda: call(store,"reschedule_session","P001","parent",{"session_id":"S001","new_datetime":"2026-12-28T17:30:00"}))

def test_escalation_and_feedback_actions(store):
    task = call(store,"escalate_to_coach","P001","parent",{"student_id":"ST001","reason":"mentor_change","summary":"Please review"})["task"]
    feedback = call(store,"log_feedback","ST001","teen",{"student_id":"ST001","text":"Workshop was too fast"})["feedback"]
    assert task["coach_id"] == "C01" and feedback["feedback_id"] == "FB-0001"
    assert len(store.actions()) == 2

def test_reset_restores_seed_sessions(store):
    call(store,"reschedule_session","P001","parent",{"session_id":"S001","new_datetime":"2026-12-28T17:30:00+05:30"})
    store.reset()
    assert store.rows("sessions")[0]["start"] == "2026-12-22T18:00:00+05:30"
    assert store.actions() == []
