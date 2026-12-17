from typing import Any
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from .store import DataStore
from .auth import authenticate
from .errors import ToolError, fail
from .tools import HANDLERS, tool_list

app = FastAPI(title="Alcovia Internal Tools API", version="1.0.0")
store = DataStore()

class ToolRequest(BaseModel):
    caller_id: str = Field(min_length=1)
    role: str
    args: dict[str, Any] = Field(default_factory=dict)

@app.exception_handler(ToolError)
async def tool_error_handler(request: Request, exc: ToolError):
    return JSONResponse(status_code=200, content={"ok": False, "error": {"code": exc.code, "message": exc.message}})

@app.exception_handler(RequestValidationError)
async def request_validation_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=200, content={"ok": False, "error": {"code": "invalid_request", "message": "Request body is missing required fields or has invalid types"}})

@app.get("/health")
def health():
    return {"ok": True, "service": "alcovia-tools"}

@app.get("/tools")
def get_tools():
    return {"tools": tool_list()}

@app.post("/tools/{tool_name}")
def call_tool(tool_name: str, payload: ToolRequest):
    handler = HANDLERS.get(tool_name)
    if handler is None:
        fail("not_found", f"Unknown tool: {tool_name}")
    required = {"list_students": [], "get_roadmap": ["student_id"], "list_sessions": ["student_id"], "get_progress": ["student_id"], "search_faqs": ["query"], "reschedule_session": ["session_id", "new_datetime"], "escalate_to_coach": ["student_id", "reason", "summary"], "log_feedback": ["student_id", "text"]}[tool_name]
    missing = [k for k in required if k not in payload.args or payload.args[k] is None or payload.args[k] == ""]
    if missing:
        fail("invalid_request", f"Missing required argument(s): {', '.join(missing)}")
    caller_id = authenticate(store, payload.caller_id, payload.role)
    return {"ok": True, "data": handler(store, caller_id, payload.role, payload.args)}

@app.post("/reset")
def reset():
    store.reset()
    return {"ok": True, "data": {"message": "Dataset restored and actions log cleared"}}
