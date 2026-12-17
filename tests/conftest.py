import json
import pytest
from app.store import DataStore

@pytest.fixture
def store(tmp_path):
    data = {
      "students":[{"student_id":"ST001","name":"Ishaan Verma","grade":8,"coach_id":"C01","parent_ids":["P001"],"status":"active","phone":"private"},{"student_id":"ST002","name":"Other Student","grade":9,"coach_id":"C02","parent_ids":["P002"],"status":"active","phone":"private"}],
      "parents":[{"parent_id":"P001","name":"Parent","student_ids":["ST001"],"phone":"private","email":"private"},{"parent_id":"P002","name":"Other Parent","student_ids":["ST002"]}],
      "coaches":[{"coach_id":"C01","name":"Coach One","student_ids":["ST001"]},{"coach_id":"C02","name":"Coach Two","student_ids":["ST002"]}],
      "roadmaps":[{"student_id":"ST001","updated_at":"2026-12-01","goals":[]}],
      "sessions":[{"session_id":"S001","student_id":"ST001","type":"mentor_1on1","mentor_name":"Mentor","start":"2026-12-22T18:00:00+05:30","duration_min":45,"status":"scheduled","internal_note":"DO NOT LEAK","summary_for_family":"Family-safe summary"},{"session_id":"S001","student_id":"ST001","type":"mentor_1on1","mentor_name":"Mentor","start":"2026-12-22T18:00:00+05:30","duration_min":45,"status":"scheduled","internal_note":"DO NOT LEAK","summary_for_family":"Family-safe summary"}],
      "progress_logs":[{"log_id":"L1","student_id":"st001","date":"17/12/2026","text":"Progress"}],
      "faqs":[{"faq_id":"F1","question":"How do I reschedule a session?","answer":"12 hours notice and up to 3 per month.","updated_at":"2026-09-01","audience":"all"},{"faq_id":"F2","question":"How do I reschedule a session?","answer":"Old policy","updated_at":"2025-01-01","audience":"all"},{"faq_id":"F3","question":"Internal escalation SLA","answer":"Secret policy","updated_at":"2026-01-01","audience":"internal"}],
      "meta":{"now":"2026-12-21T10:00:00+05:30","timezone":"Asia/Kolkata"},
      "sample_calls":[]
    }
    for name, value in data.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(value))
    return DataStore(tmp_path, tmp_path / "actions_log.jsonl")
