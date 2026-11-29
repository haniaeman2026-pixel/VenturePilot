import json
import os
import re
import uuid
import secrets
import threading
from pathlib import Path
from html import escape
from fastapi import FastAPI, HTTPException, UploadFile, File, Query
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.schemas import StartupRequest, ApprovalRequest, SettingsRequest, RevisionRequest, ChatRequest
from app.database import (
    init_db, save_session, get_session, list_sessions, get_events, log_event,
    delete_session, add_document, list_documents, get_document, delete_document,
    create_share, get_shared, add_chat_message, list_chat_messages
)
from app.knowledge import retrieve_context
from app.workflow import workflow, ORDER
from app.report import build_pdf
from app.controls import register, get as get_control, request_pause, request_resume, request_cancel, cleanup

app = FastAPI(
    title="VenturePilot AI",
    version="2.0.0",
    description="Evidence-aware multi-agent startup strategy and decision intelligence workspace."
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)
_jobs = {}
_jobs_lock = threading.Lock()

@app.on_event("startup")
def startup():
    init_db()

def _public_session(row):
    payload = json.loads(row["payload"])
    return {
        "session_id": row["session_id"], "status": row["status"],
        "created_at": row["created_at"], "updated_at": row["updated_at"],
        "idea": row["idea"], "agent_status": payload.get("agent_status", {}),
        "agent_modes": payload.get("agent_modes", {}),
        "approval": payload.get("approval", {"approved": False, "notes": ""})
    }

def _execute_strategy(session_id, request):
    state = {
        "request": request,
        "session_id": session_id,
        "knowledge_context": retrieve_context(
            request.get("idea", "") + " " + request.get("industry", "") + " " + request.get("target_market", "")
        ),
        "errors": [],
        "status": "running",
        "approval": {"approved": False, "notes": ""},
        "agent_status": {key: "queued" for key in ORDER},
        "agent_modes": {}
    }
    save_session(session_id, request["idea"], "running", state)
    log_event(session_id, "Orchestrator", "started", "Six-agent LangGraph workflow started.")
    try:
        result = workflow.invoke(state)
        control = get_control(session_id)
        if result.get("status") == "cancelled" or (control and control["cancel"].is_set()):
            final_status = "cancelled"
            result["status"] = final_status
        else:
            final_status = "awaiting_approval"
            result["status"] = final_status
            result["final_report"] = result.get("investor_pitch", {})
        save_session(session_id, request["idea"], final_status, result)
        log_event(session_id, "Orchestrator", final_status,
                  "Workflow stopped by founder." if final_status == "cancelled"
                  else "All specialist agents completed. Founder review is required.")
    except Exception as exc:
        state["status"] = "failed"
        state.setdefault("errors", []).append(str(exc))
        save_session(session_id, request["idea"], "failed", state)
        log_event(session_id, "Orchestrator", "failed", str(exc))
    finally:
        with _jobs_lock:
            _jobs.pop(session_id, None)
        cleanup(session_id)

def _settings_env_update(values):
    env_path = BASE_DIR / ".env"
    existing = {}
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                existing[k.strip()] = v.strip().strip('"').strip("'")
    for key, value in values.items():
        if value is not None:
            existing[key] = str(value)
    lines = [
        f"GROQ_API_KEY={existing.get('GROQ_API_KEY', '')}",
        f"GROQ_MODEL={existing.get('GROQ_MODEL', 'openai/gpt-oss-20b')}",
        f"TEMPERATURE={existing.get('TEMPERATURE', '0.25')}"
    ]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if values.get("groq_api_key") is not None:
        settings.groq_api_key = values["groq_api_key"]
    if values.get("groq_model") is not None:
        settings.groq_model = values["groq_model"]
    if values.get("temperature") is not None:
        settings.temperature = float(values["temperature"])

@app.get("/api/health")
def health():
    return {
        "status": "ok", "service": "VenturePilot AI", "version": app.version,
        "ai_mode": "groq" if settings.groq_api_key else "demo",
        "model": settings.groq_model,
        "active_jobs": len(_jobs)
    }

@app.get("/api/analytics")
def analytics():
    sessions = list_sessions(limit=1000)
    counts = {"total": len(sessions), "approved": 0, "awaiting_approval": 0,
              "running": 0, "failed": 0, "cancelled": 0}
    for row in sessions:
        if row["status"] in counts:
            counts[row["status"]] += 1
    return counts

@app.get("/api/agents")
def agents():
    from app.agents import AGENTS
    return {"agents": [
        {"id": key, "name": value[0], "responsibility": value[1], "order": i + 1}
        for i, (key, value) in enumerate(AGENTS.items())
    ]}

@app.post("/api/strategy/start", status_code=202)
def start_strategy(data: StartupRequest):
    session_id = data.session_id or str(uuid.uuid4())
    request = data.model_dump()
    request["session_id"] = session_id
    register(session_id)
    initial = {
        "request": request, "status": "running", "approval": {"approved": False, "notes": ""},
        "agent_status": {key: "queued" for key in ORDER}, "agent_modes": {}, "errors": []
    }
    save_session(session_id, data.idea, "running", initial)
    with _jobs_lock:
        _jobs[session_id] = {"thread": None}
    thread = threading.Thread(target=_execute_strategy, args=(session_id, request), daemon=True)
    with _jobs_lock:
        _jobs[session_id]["thread"] = thread
    thread.start()
    return {"session_id": session_id, "status": "running", "ai_mode": "groq" if settings.groq_api_key else "demo"}

@app.post("/api/strategy")
def create_strategy_compat(data: StartupRequest):
    """Synchronous compatibility endpoint for API clients."""
    session_id = data.session_id or str(uuid.uuid4())
    request = data.model_dump()
    request["session_id"] = session_id
    register(session_id)
    _execute_strategy(session_id, request)
    row = get_session(session_id)
    payload = json.loads(row["payload"])
    return {
        "session_id": session_id, "status": row["status"],
        "ai_mode": "groq" if settings.groq_api_key else "demo",
        "results": {key: payload.get(key, {}) for key in ORDER},
        "approval": payload.get("approval", {}), "errors": payload.get("errors", [])
    }

@app.get("/api/strategy/{session_id}/status")
def strategy_status(session_id: str):
    row = get_session(session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    payload = json.loads(row["payload"])
    return {
        "session_id": session_id, "status": row["status"],
        "agent_status": payload.get("agent_status", {}),
        "agent_modes": payload.get("agent_modes", {}),
        "results": {key: payload.get(key, {}) for key in ORDER if key in payload},
        "errors": payload.get("errors", []),
        "approval": payload.get("approval", {"approved": False, "notes": ""}),
        "events": get_events(session_id)
    }

@app.post("/api/strategy/{session_id}/control/{action}")
def strategy_control(session_id: str, action: str):
    row = get_session(session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    if row["status"] != "running":
        raise HTTPException(status_code=409, detail="Only a running workflow can be controlled.")
    actions = {"pause": request_pause, "resume": request_resume, "cancel": request_cancel}
    if action not in actions:
        raise HTTPException(status_code=400, detail="Action must be pause, resume, or cancel.")
    found = actions[action](session_id)
    if not found:
        raise HTTPException(status_code=409, detail="The workflow control is no longer active.")
    log_event(session_id, "Orchestrator", action, f"Founder requested {action}.")
    return {"session_id": session_id, "control": action, "accepted": True}

@app.get("/api/sessions")
def sessions(q: str = Query(default="", max_length=200), limit: int = Query(default=100, ge=1, le=500)):
    return {"sessions": list_sessions(limit=limit, query=q)}

@app.get("/api/sessions/{session_id}")
def session_detail(session_id: str):
    row = get_session(session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"session_id": session_id, "status": row["status"],
            "payload": json.loads(row["payload"]), "events": get_events(session_id)}

@app.post("/api/sessions/{session_id}/save")
def save_to_history(session_id: str):
    row = get_session(session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Session not found.")
    payload = json.loads(row["payload"])
    payload["saved_to_history"] = True
    save_session(session_id, row["idea"], row["status"], payload)
    log_event(session_id, "Workspace", "saved", "Strategy saved to workspace history.")
    return {"saved": True, "session_id": session_id}

@app.delete("/api/sessions/{session_id}")
def remove_session(session_id: str):
    if not delete_session(session_id):
        raise HTTPException(status_code=404, detail="Session not found.")
    return {"deleted": True, "session_id": session_id}

@app.post("/api/sessions/{session_id}/approval")
def approve(session_id: str, data: ApprovalRequest):
    row = get_session(session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Session not found.")
    if row["status"] not in ("awaiting_approval", "approved", "changes_requested"):
        raise HTTPException(status_code=409, detail="Wait until the strategy workflow is complete.")
    payload = json.loads(row["payload"])
    payload["approval"] = {"approved": data.approved, "notes": data.notes}
    payload["status"] = "approved" if data.approved else "changes_requested"
    save_session(session_id, row["idea"], payload["status"], payload)
    log_event(session_id, "Human Review", payload["status"], data.notes or "Review decision submitted.")
    return {"session_id": session_id, "status": payload["status"], "approval": payload["approval"]}

@app.post("/api/sessions/{session_id}/revision")
def request_revision(session_id: str, data: RevisionRequest):
    row = get_session(session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Session not found.")
    payload = json.loads(row["payload"])
    payload["revision_notes"] = data.notes
    payload["approval"] = {"approved": False, "notes": data.notes}
    save_session(session_id, row["idea"], "changes_requested", payload)
    log_event(session_id, "Human Review", "changes_requested", data.notes)
    return {"status": "changes_requested", "notes": data.notes,
            "message": "Revision notes saved. Start a new strategy run to regenerate agent findings."}

@app.get("/api/sessions/{session_id}/report.pdf")
def download_report(session_id: str):
    row = get_session(session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Session not found.")
    payload = json.loads(row["payload"])
    if not payload.get("approval", {}).get("approved"):
        raise HTTPException(status_code=409, detail="Approve this strategy before exporting the final report.")
    pdf = build_pdf(payload)
    return StreamingResponse(pdf, media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="venturepilot-{session_id[:8]}.pdf"',
                 "Cache-Control": "no-store"})

@app.post("/api/sessions/{session_id}/share")
def share_report(session_id: str):
    row = get_session(session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Session not found.")
    payload = json.loads(row["payload"])
    if not payload.get("approval", {}).get("approved"):
        raise HTTPException(status_code=409, detail="Approve the strategy before sharing its report.")
    token = secrets.token_urlsafe(24)
    create_share(token, session_id)
    return {"token": token, "url": f"/shared/{token}"}

@app.get("/shared/{token}", response_class=HTMLResponse)
def shared_report(token: str):
    row = get_shared(token)
    if not row:
        raise HTTPException(status_code=404, detail="Shared report not found.")
    payload = json.loads(row["payload"])
    request = payload.get("request", {})
    sections = []
    titles = [
        ("validation", "Startup idea validation"), ("market_research", "Market research"),
        ("competitor_analysis", "Competitor analysis"), ("business_model", "Business model"),
        ("financial_plan", "Financial planning"), ("investor_pitch", "Investor pitch")
    ]
    for key, title in titles:
        value = json.dumps(payload.get(key, {}), indent=2, ensure_ascii=False)
        sections.append(f"<section><h2>{escape(title)}</h2><pre>{escape(value)}</pre></section>")
    html = f"""<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width'>
    <title>VenturePilot shared strategy</title><style>body{{font:15px system-ui;background:#0b1020;color:#e8edf8;max-width:1000px;margin:40px auto;padding:0 20px}}
    h1{{color:#8ce4d2}}section{{background:#141d31;border:1px solid #293651;border-radius:14px;padding:20px;margin:16px 0}}
    pre{{white-space:pre-wrap;overflow-wrap:anywhere;color:#c5d0e4;line-height:1.6}}.meta{{color:#a5b2c9}}</style></head><body>
    <h1>VenturePilot AI · Strategy Report</h1><p class='meta'>{escape(request.get('industry',''))} · {escape(request.get('location',''))}</p>
    <h2>{escape(request.get('idea','Startup strategy'))}</h2>{''.join(sections)}
    <p class='meta'>Planning support only. Validate assumptions and evidence independently.</p></body></html>"""
    return HTMLResponse(html)

@app.get("/api/sessions/{session_id}/chat")
def get_chat(session_id: str):
    if not get_session(session_id):
        raise HTTPException(status_code=404, detail="Strategy not found.")
    return {"messages": list_chat_messages(session_id)}

@app.post("/api/sessions/{session_id}/chat")
def chat_with_advisor(session_id: str, data: ChatRequest):
    row = get_session(session_id)
    if not row:
        raise HTTPException(status_code=404, detail="Strategy not found.")
    payload = json.loads(row["payload"])
    add_chat_message(session_id, "user", data.message)
    if not settings.groq_api_key:
        answer = "Demo mode is active. Add a Groq API key in Settings to ask the strategy advisor follow-up questions. Your message has been saved in this strategy's chat history."
    else:
        try:
            from groq import Groq
            history = list_chat_messages(session_id)[-12:]
            messages = [{"role": "system", "content": "You are VenturePilot's startup strategy advisor. Answer using the selected strategy context. Distinguish evidence from assumptions, avoid inventing market facts, and be concise and actionable. Strategy context: " + json.dumps({k: payload.get(k) for k in ORDER}, ensure_ascii=False)[:14000]}]
            messages.extend({"role": m["role"], "content": m["content"]} for m in history if m["role"] in ("user", "assistant"))
            completion = Groq(api_key=settings.groq_api_key).chat.completions.create(
                model=settings.groq_model, messages=messages, temperature=settings.temperature, max_tokens=1200
            )
            answer = completion.choices[0].message.content or "I could not generate a response. Please try again."
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Advisor request failed: {str(exc)[:300]}")
    add_chat_message(session_id, "assistant", answer)
    return {"answer": answer, "messages": list_chat_messages(session_id)}

@app.get("/api/knowledge")
def knowledge_list():
    return {"documents": list_documents()}

@app.post("/api/knowledge/upload")
async def knowledge_upload(file: UploadFile = File(...)):
    original = Path(file.filename or "document").name
    suffix = Path(original).suffix.lower()
    if suffix not in {".txt", ".md", ".pdf", ".docx"}:
        raise HTTPException(status_code=415, detail="Supported formats: TXT, MD, PDF, DOCX.")
    raw = await file.read()
    if len(raw) > 12 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds the 12 MB limit.")
    doc_id = str(uuid.uuid4())
    stored_name = f"{doc_id}.txt"
    try:
        if suffix in {".txt", ".md"}:
            text = raw.decode("utf-8", errors="replace")
        elif suffix == ".pdf":
            from pypdf import PdfReader
            import io
            reader = PdfReader(io.BytesIO(raw))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            from docx import Document
            import io
            doc = Document(io.BytesIO(raw))
            text = "\n".join(p.text for p in doc.paragraphs)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read document: {exc}")
    if not text.strip():
        raise HTTPException(status_code=400, detail="No readable text was found in this document.")
    (UPLOAD_DIR / stored_name).write_text(text[:1_000_000], encoding="utf-8")
    # RAG retrieves from this folder; keep a source file with a safe generated name.
    kb_path = BASE_DIR / "knowledge_base" / f"uploaded_{doc_id}.txt"
    kb_path.write_text(text[:1_000_000], encoding="utf-8")
    add_document({"id": doc_id, "filename": original, "stored_name": stored_name,
                  "content_type": file.content_type, "size_bytes": len(raw), "status": "indexed"})
    log_event("knowledge-base", "Knowledge Base", "indexed", f"Indexed {original}")
    return {"id": doc_id, "filename": original, "size_bytes": len(raw), "status": "indexed"}

@app.delete("/api/knowledge/{doc_id}")
def knowledge_delete(doc_id: str):
    doc = get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    (UPLOAD_DIR / doc["stored_name"]).unlink(missing_ok=True)
    (BASE_DIR / "knowledge_base" / f"uploaded_{doc_id}.txt").unlink(missing_ok=True)
    delete_document(doc_id)
    return {"deleted": True}

@app.get("/api/settings")
def get_settings():
    return {"groq_configured": bool(settings.groq_api_key),
            "groq_api_key_masked": ("••••••••" + settings.groq_api_key[-4:]) if settings.groq_api_key else "",
            "groq_model": settings.groq_model, "temperature": settings.temperature,
            "database": "SQLite", "version": app.version}

@app.put("/api/settings")
def update_settings(data: SettingsRequest):
    values = {"groq_api_key": data.groq_api_key, "groq_model": data.groq_model,
              "temperature": data.temperature}
    _settings_env_update(values)
    return get_settings()

@app.get("/api/system")
def system_status():
    return {"api": "online", "database": "SQLite",
            "database_file_exists": (BASE_DIR / settings.database_path).exists(),
            "knowledge_documents": len(list_documents()),
            "active_workflows": len(_jobs), "version": app.version}

# Serve static frontend last so API routes remain reachable.
app.mount("/", StaticFiles(directory=str(BASE_DIR / "frontend"), html=True), name="frontend")
