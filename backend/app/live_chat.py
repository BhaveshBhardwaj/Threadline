"""Local chat actions, persistent commitment capture, and workflow preflight routes."""

import json
import re
import calendar
from datetime import date, datetime, timedelta
from typing import Any
from uuid import uuid4
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .db import connect, json_value, now_iso
from .preference_model import extract_features, predict_approval
from .conformal import evaluate_conformal_gate
from .scam import inspect_message
from .world_model import simulate_forward_horizon
from .mcp_connectors import get_all_available_tools
from .workflows import CompilePreviewRequest, compile_preview

router = APIRouter(prefix="/api/live", tags=["live_assistant"])


class ChatMessage(BaseModel):
    role: str  # 'user' | 'assistant' | 'system'
    content: str


class LiveChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=10000)
    history: list[ChatMessage] = Field(default_factory=list)
    continuous_mode: bool = False
    context_hint: str | None = None
    request_id: str | None = Field(default=None, min_length=8, max_length=80, pattern=r"^[A-Za-z0-9._:-]+$")
    session_id: str | None = Field(default=None, min_length=8, max_length=80, pattern=r"^[A-Za-z0-9._:-]+$")


@router.post("/sessions")
def create_chat_session():
    session_id = "chat_" + uuid4().hex[:16]
    now = now_iso()
    with connect() as db:
        db.execute("INSERT INTO chat_sessions(id,title,created_at,updated_at) VALUES(?,?,?,?)",
                   (session_id, "New conversation", now, now))
    return {"session_id": session_id, "title": "New conversation", "created_at": now, "updated_at": now}


@router.get("/sessions")
def list_chat_sessions():
    with connect() as db:
        rows = db.execute("SELECT id,title,created_at,updated_at FROM chat_sessions ORDER BY updated_at DESC LIMIT 50").fetchall()
    return [dict(row) for row in rows]


@router.get("/sessions/{session_id}")
def get_chat_session(session_id: str):
    with connect() as db:
        session = db.execute("SELECT id,title,created_at,updated_at FROM chat_sessions WHERE id=?", (session_id,)).fetchone()
        if not session:
            raise HTTPException(404, "Chat session not found")
        rows = db.execute("SELECT role,content,model,action_json,created_at FROM chat_messages WHERE session_id=? ORDER BY created_at,rowid", (session_id,)).fetchall()
    messages = []
    for row in rows:
        item = dict(row)
        response = json_value(item.pop("action_json"), {}) or {}
        item["voice_summary"] = response.get("voice_summary")
        item["action_executed"] = response.get("action_executed")
        messages.append(item)
    return {"session": dict(session), "messages": messages}


def _persist_chat_message(session_id: str, role: str, content: str, request_id: str | None,
                          model: str | None = None, response: dict[str, Any] | None = None) -> None:
    now = now_iso()
    with connect() as db:
        db.execute("INSERT OR IGNORE INTO chat_messages(id,session_id,role,content,model,action_json,request_id,created_at) VALUES(?,?,?,?,?,?,?,?)",
                   ("msg_" + uuid4().hex[:16], session_id, role, content, model,
                    json.dumps(response, ensure_ascii=False) if response else None, request_id, now))
        if role == "user":
            db.execute("UPDATE chat_sessions SET title=CASE WHEN title='New conversation' THEN ? ELSE title END,updated_at=? WHERE id=?",
                       (content.strip()[:72] or "New conversation", now, session_id))
        else:
            db.execute("UPDATE chat_sessions SET updated_at=? WHERE id=?", (now, session_id))


def get_user_context_snapshot() -> dict[str, Any]:
    """Retrieve compressed live workspace state for the conversational agent."""
    with connect() as db:
        loops = db.execute(
            "SELECT id, title, kind, due_at, confidence FROM loops WHERE status='open' ORDER BY due_at IS NULL, due_at LIMIT 15"
        ).fetchall()
        sources_count = db.execute("SELECT COUNT(*) as c FROM sources").fetchone()["c"]
        actions_pending = db.execute("SELECT COUNT(*) as c FROM actions WHERE status='pending'").fetchone()["c"]
        recent_sources = db.execute("SELECT title, kind, created_at FROM sources ORDER BY created_at DESC LIMIT 3").fetchall()
        pref_weights = db.execute("SELECT value FROM app_settings WHERE key='bayesian_preference_weights'").fetchone()

    horizon = simulate_forward_horizon()
    return {
        "open_loops": [dict(r) for r in loops],
        "total_sources": sources_count,
        "pending_actions": actions_pending,
        "recent_sources": [dict(r) for r in recent_sources],
        "horizon_summary": horizon.get("morning_recommendation", "Workload steady"),
        "horizon_bottlenecks": horizon.get("bottlenecks", []),
        "weights": json_value(pref_weights["value"], []) if pref_weights else [],
        "today": date.today().isoformat(),
        "day_of_week": datetime.now().strftime("%A"),
    }


def _next_month_day(day: int, today: date) -> date:
    year, month = today.year, today.month
    for _ in range(24):
        if day <= calendar.monthrange(year, month)[1]:
            candidate = date(year, month, day)
            if candidate >= today:
                return candidate
        month += 1
        if month > 12:
            year, month = year + 1, 1
    raise ValueError("Could not calculate the next monthly occurrence")


def _capture_chat_commitment(user_text: str, request_id: str | None,
                             evidence_text: str | None = None) -> dict[str, Any] | None:
    """Capture explicit local task/event requests, including common recurring dates."""
    text = re.sub(r"\s+", " ", user_text).strip()
    lower = text.casefold()
    monthly_day = None
    day_match = re.search(r"\b(?:every|each)\s+(\d{1,2})(?:st|nd|rd|th)?\s+(?:of|oof)\s+(?:the\s+)?month\b", lower)
    if not day_match:
        day_match = re.search(r"\b(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\s*(?:of\s*)?(?:every|each)\s*month\b", lower)
    if not day_match:
        day_match = re.search(r"\b(?:every|each)\s*month\s+(?:on\s+)?(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\b", lower)
    if day_match:
        possible_day = int(day_match.group(1))
        if 1 <= possible_day <= 31:
            monthly_day = possible_day

    weekly_match = re.search(r"\b(?:every|each)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", lower)
    daily = bool(re.search(r"\b(?:every|each)\s+day\b", lower))
    recurrence_rule = None
    next_date = None
    recurrence_detail = None
    today = date.today()
    if monthly_day:
        recurrence_rule = f"FREQ=MONTHLY;BYMONTHDAY={monthly_day}"
        next_date = _next_month_day(monthly_day, today)
        recurrence_detail = f"Repeats monthly on day {monthly_day}."
        if next_date.day != monthly_day:
            recurrence_detail += f" The next valid occurrence is {next_date.isoformat()}."
    elif weekly_match:
        weekday = weekly_match.group(1)
        weekday_index = {name.casefold(): index for index, name in enumerate(calendar.day_name)}[weekday]
        offset = (weekday_index - today.weekday()) % 7
        next_date = today + timedelta(days=offset)
        recurrence_rule = f"FREQ=WEEKLY;BYDAY={weekday[:2].upper()}"
        recurrence_detail = f"Repeats every {weekday.title()}."
    elif daily:
        recurrence_rule = "FREQ=DAILY"
        next_date = today
        recurrence_detail = "Repeats daily."

    # A recurrence phrase or an incidental verb like “go” is not a save command.
    # Only an imperative capture request is allowed to create memory.
    explicit_capture = bool(re.match(r"^(?:please\s+)?(?:add|create|track|remember|note|schedule|save|remind me)\b", lower))
    if not explicit_capture:
        return None

    title = text
    title = re.sub(r"^(?:please\s+)?(?:add|create|track|remember|note|schedule|save)(?:\s+(?:this|that|a|an|the|event|task|reminder|appointment))?\s+", "", title, flags=re.I)
    title = re.sub(r"\b(?:every|each)\s+\d{1,2}(?:st|nd|rd|th)?\s+(?:of|oof)\s+(?:the\s+)?month\b", " ", title, flags=re.I)
    title = re.sub(r"\b(?:the\s+)?\d{1,2}(?:st|nd|rd|th)?\s*(?:of\s*)?(?:every|each)\s*month\b", " ", title, flags=re.I)
    title = re.sub(r"\b(?:every|each)\s*month\s+(?:on\s+)?(?:the\s+)?\d{1,2}(?:st|nd|rd|th)?\b", " ", title, flags=re.I)
    title = re.sub(r"\b(?:every|each)\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|day)\b", " ", title, flags=re.I)
    title = re.sub(r"\b(?:on|at)\s+(?:the\s+)?\d{1,2}(?:st|nd|rd|th)?\b", " ", title, flags=re.I)
    title = re.sub(r"\b(?:i|we)\s+(?:(?:will|can|should)\s+)?", "", title, flags=re.I)
    title = re.sub(r"\s+", " ", title).strip(" .,!?:;-\t")
    if not title or len(title) > 180:
        return {"type": "capture_needs_detail", "message": "I can save this, but please include what the task or event is called."}

    normalized_title = title[0].upper() + title[1:]
    kind = "appointment" if recurrence_rule or re.search(r"\b(meet|meeting|visit|appointment|event|calendar|go|attend|class|practice|cricket)\b", title, re.I) else "task"
    now = now_iso()
    loop_id = "loop_chat_" + uuid4().hex[:12]
    evidence = json.dumps([{"source": "Live Assistant", "quote": evidence_text or text}], ensure_ascii=False)
    detail = recurrence_detail or "Captured directly from the user's chat request."

    with connect() as db:
        existing = None
        if request_id:
            existing = db.execute("SELECT * FROM loops WHERE request_id=?", (request_id,)).fetchone()
        if not existing:
            existing = db.execute(
                "SELECT * FROM loops WHERE status='open' AND lower(title)=lower(?) AND kind=? "
                "AND COALESCE(recurrence_rule,'')=COALESCE(?,'') LIMIT 1",
                (normalized_title, kind, recurrence_rule),
            ).fetchone()
        if existing:
            loop = dict(existing)
            created = False
        else:
            db.execute(
                """INSERT INTO loops(id,title,detail,kind,status,due_at,confidence,evidence,created_at,updated_at,source_id,recurrence_rule,request_id)
                   VALUES(?,?,?,?,'open',?,0.98,?,?,?,NULL,?,?)""",
                (loop_id, normalized_title, detail, kind, next_date.isoformat() if next_date else None, evidence, now, now, recurrence_rule, request_id),
            )
            db.execute("INSERT INTO activity(id,event_type,detail,created_at) VALUES(?,?,?,?)",
                       (str(uuid4()), "loop_created", f"Captured from Live Assistant: {normalized_title}", now))
            loop = {"id": loop_id, "title": normalized_title, "kind": kind,
                    "due_at": next_date.isoformat() if next_date else None, "recurrence_rule": recurrence_rule}
            created = True

    recurrence_label = f" It repeats ({recurrence_rule})." if recurrence_rule else ""
    due_label = f" Next occurrence: {next_date.isoformat()}." if next_date else ""
    verb = "Saved" if created else "Already saved"
    return {"type": "loop_created", "title": loop["title"], "loop_id": loop["id"],
            "kind": loop.get("kind", kind), "due_at": loop.get("due_at"),
            "recurrence_rule": loop.get("recurrence_rule"), "created": created,
            "message": f"{verb} '{loop['title']}' to your open loops.{due_label}{recurrence_label}"}


def _handle_loop_deletion(user_text: str) -> dict[str, Any] | None:
    lower = re.sub(r"\s+", " ", user_text.strip().casefold())
    quoted = re.match(r"^(?:please\s+)?(?:delete|remove|forget)\s+(?:the\s+)?(?:\"([^\"]+)\"|'([^']+)'|“([^”]+)”|‘([^’]+)’)\s*$", lower)
    match = re.match(r"^(?:please\s+)?(?:delete|remove|forget)\s+(.+)$", lower)
    if not quoted and not match:
        return None
    quoted_target = next((item for item in quoted.groups() if item is not None), None) if quoted else None
    target = quoted_target if quoted_target is not None else re.sub(
        r"\b(?:from (?:my )?memory|from (?:my )?open loops?|open loops?|commitments?|tasks?|loops?)\b", " ", match.group(1)
    )
    if quoted_target is None:
        target = re.sub(r"^(?:the|my|this|that)\s+", "", target)
    target = target.strip(" .,!?:;\t\"'")
    if not target or (quoted_target is None and target in {"it", "that", "this", "them", "all", "everything"}):
        return {"type": "loop_delete_needs_title", "message": "Tell me the exact commitment title to delete. I did not remove anything."}

    with connect() as db:
        rows = db.execute("SELECT id,title FROM loops WHERE status='open' AND lower(title)=lower(?)", (target,)).fetchall()
        if not rows:
            rows = db.execute("SELECT id,title FROM loops WHERE status='open' AND lower(title) LIKE ? ORDER BY created_at DESC LIMIT 10", (f"%{target}%",)).fetchall()
        # Do not guess if a broad word could refer to unrelated loop titles.
        exact_titles = {row["title"].casefold() for row in rows}
        if len(rows) and len(exact_titles) > 1:
            choices = ", ".join(sorted({row["title"] for row in rows}))
            return {"type": "loop_delete_needs_title", "message": f"I found multiple matches ({choices}). Tell me which exact title to delete; nothing was removed."}
        if not rows:
            return {"type": "loop_deleted", "deleted_count": 0, "message": f"I couldn't find an open commitment titled '{target}'. Nothing was removed."}
        titles = sorted({row["title"] for row in rows})
        ids = [row["id"] for row in rows]
        db.executemany("DELETE FROM loops WHERE id=?", [(loop_id,) for loop_id in ids])
        db.execute("INSERT INTO activity(id,event_type,detail,created_at) VALUES(?,?,?,?)",
                   (str(uuid4()), "chat_loop_deleted", f"Deleted from chat: {', '.join(titles)} ({len(ids)} row(s))", now_iso()))
    label = ", ".join(f'"{title}"' for title in titles)
    return {"type": "loop_deleted", "titles": titles, "deleted_count": len(ids),
            "message": f"Deleted {label} from open-loop memory."}


def _is_schedule_question(text: str) -> bool:
    lower = text.casefold()
    return bool(re.search(r"\b(when (?:do|will|should|can|am) i|when (?:is|was) my|when am i|what (?:date|time) (?:is|was))\b", lower))


def _handle_contextual_save(user_text: str, session_id: str | None, request_id: str | None) -> dict[str, Any] | None:
    """Resolve a short confirmation only when the immediately preceding chat invited saving."""
    normalized = re.sub(r"\s+", " ", user_text.casefold()).strip(" .,!?:;")
    is_save_command = bool(re.fullmatch(
        r"(?:(?:yes|yeah|yep|yup|sure|okay|ok|please)\s+)*(?:save|remember|add|track)\s+(?:it|that|this)",
        normalized,
    ))
    is_affirmation = bool(re.fullmatch(
        r"(?:yes|yeah|yep|yup|sure|okay|ok)(?:\s+please)?|"
        r"(?:(?:yes|yeah|yep|yup|sure|okay|ok)\s+)?do\s+(?:it|that)|"
        r"go ahead(?:\s+and\s+(?:save|do)\s+(?:it|that))?",
        normalized,
    ))
    if not (is_save_command or is_affirmation):
        return None
    if not session_id:
        return {"type": "capture_needs_detail", "message": "Tell me what you want me to save; I don't know what 'it' refers to."}

    with connect() as db:
        current = db.execute(
            "SELECT rowid FROM chat_messages WHERE session_id=? AND role='user' AND request_id IS ? ORDER BY rowid DESC LIMIT 1",
            (session_id, request_id),
        ).fetchone()
        if not current:
            current = db.execute(
                "SELECT rowid FROM chat_messages WHERE session_id=? AND role='user' ORDER BY rowid DESC LIMIT 1",
                (session_id,),
            ).fetchone()
        if not current:
            return {"type": "capture_needs_detail", "message": "Tell me what you want me to save; I don't know what 'it' refers to."}
        previous_assistant = db.execute(
            "SELECT rowid,content,action_json FROM chat_messages WHERE session_id=? AND role='assistant' AND rowid<? ORDER BY rowid DESC LIMIT 1",
            (session_id, current["rowid"]),
        ).fetchone()
        if not previous_assistant:
            return {"type": "capture_needs_detail", "message": "Tell me what you want me to save; I don't know what 'it' refers to."}
        prior_result = json_value(previous_assistant["action_json"], {}) or {}
        prior_action = prior_result.get("action_executed") or {}
        if prior_action.get("type") == "loop_created":
            title = prior_action.get("title", "that commitment")
            return {"type": "loop_created", "title": title, "loop_id": prior_action.get("loop_id"),
                    "due_at": prior_action.get("due_at"), "recurrence_rule": prior_action.get("recurrence_rule"),
                    "created": False, "message": f"Already saved '{title}' to your open loops."}
        invitation = previous_assistant["content"].casefold()
        if not any(phrase in invitation for phrase in (
            "i can save it if you ask me to remember or add it",
            "say 'yes' or 'save it' and i'll save this commitment",
        )):
            return {"type": "capture_needs_detail", "message": "I don't have an unsaved item in this conversation. Tell me what you want me to save."}
        previous_user = db.execute(
            "SELECT content FROM chat_messages WHERE session_id=? AND role='user' AND rowid<? ORDER BY rowid DESC LIMIT 1",
            (session_id, previous_assistant["rowid"]),
        ).fetchone()

    if not previous_user:
        return {"type": "capture_needs_detail", "message": "Tell me what you want me to save; I don't know what 'it' refers to."}
    statement = previous_user["content"].strip()
    if _is_schedule_question(statement) or re.match(r"^(?:yes|yeah|yep|please)?\s*(?:save|remember|add|track)\b", statement, re.I):
        return {"type": "capture_needs_detail", "message": "I don't have a clear unsaved task to save. Tell me the activity and when it should happen."}
    result = _capture_chat_commitment("Remember " + statement, request_id, evidence_text=statement)
    if result and result.get("type") == "loop_created":
        return result
    return {"type": "capture_needs_detail", "message": "I couldn't identify the task or date from that message. Please say what to save and when."}


def _handle_loop_list_question(user_text: str) -> dict[str, Any] | None:
    lower = user_text.casefold()
    if not re.search(r"\b(show|list|tell me|what have i saved|what did i save|what do i have)\b", lower):
        return None
    if not re.search(r"\b(open loops?|commitments?|saved|memory|tasks?|plans?)\b", lower):
        return None
    with connect() as db:
        rows = db.execute("SELECT id,title,due_at,recurrence_rule FROM loops WHERE status='open' ORDER BY due_at IS NULL,due_at,created_at DESC LIMIT 30").fetchall()
    if not rows:
        return {"type": "memory_list", "loops": [], "message": "There are no open commitments saved in Threadline memory."}
    lines = []
    for row in rows:
        when = f" — next date {row['due_at']}" if row["due_at"] else " — no date set"
        repeat = f"; {row['recurrence_rule']}" if row["recurrence_rule"] else ""
        lines.append(f"• {row['title']}{when}{repeat}")
    return {"type": "memory_list", "loops": [dict(row) for row in rows],
            "message": "Your open commitments:\n" + "\n".join(lines)}


def _handle_loop_schedule_update(user_text: str, session_id: str | None) -> dict[str, Any] | None:
    """Update an existing loop from chat; never let an edit fall through to capture."""
    lower = re.sub(r"\s+", " ", user_text.casefold()).strip()
    if not re.search(r"\b(change|edit|update|move|shift|reschedule|make)\b", lower):
        return None

    day_pair = re.search(
        r"\b(?:change|move|shift|update|set)\s+(?:it\s+from\s+|the\s+)?(\d{1,2})(?:st|nd|rd|th)?\s+(?:to|into)\s+(\d{1,2})(?:st|nd|rd|th)?\b", lower
    )
    new_day_match = re.search(
        r"\b(?:to|on|every(?:\s+month)?\s+on|every|each)\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\b", lower
    )
    weekday_match = re.search(
        r"\b(?:every\s+week\s+on|every|each|on)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", lower
    )
    old_day = int(day_pair.group(1)) if day_pair else None
    new_day = int(day_pair.group(2)) if day_pair else int(new_day_match.group(1)) if new_day_match else None
    iso_date = re.search(r"\b(20\d{2})-(\d{2})-(\d{2})\b", lower)
    if new_day is not None and not 1 <= new_day <= 31:
        return {"type": "loop_update_needs_detail", "message": "Month days must be between 1 and 31. Nothing was changed."}
    if new_day is None and not weekday_match and not iso_date:
        if re.search(r"\b(it|that|this|my walk|my plan|the date|the day)\b", lower):
            return {"type": "loop_update_needs_detail", "message": "Tell me the new date or recurrence for the existing item. I did not create a new loop."}
        return None

    requested_date = None
    if iso_date:
        try:
            requested_date = date(*(int(part) for part in iso_date.groups()))
        except ValueError:
            return {"type": "loop_update_needs_detail", "message": "That date is invalid; nothing was changed."}
        if requested_date < date.today():
            return {"type": "loop_update_needs_detail", "message": "That date is in the past; nothing was changed."}

    with connect() as db:
        candidate_ids: list[str] = []
        if session_id:
            turns = db.execute(
                "SELECT action_json FROM chat_messages WHERE session_id=? AND role='assistant' ORDER BY rowid DESC LIMIT 12",
                (session_id,),
            ).fetchall()
            for turn in turns:
                payload = json_value(turn["action_json"], {}) or {}
                action = payload.get("action_executed") or {}
                if action.get("type") == "memory_schedule_lookup":
                    candidate_ids = [item["id"] for item in action.get("matches", []) if item.get("id")]
                    break
        rows = db.execute("SELECT id,title,detail,due_at,recurrence_rule,evidence FROM loops WHERE status='open' ORDER BY updated_at DESC").fetchall()
        if candidate_ids:
            scoped = [row for row in rows if row["id"] in candidate_ids]
            if scoped:
                rows = scoped
        stop_words = {"change", "edit", "update", "move", "shift", "reschedule", "make", "from", "into", "every", "each", "month", "weekly", "week", "monthly", "the", "this", "that", "with", "date", "day", "please", "schedule", "commitment", "event", "plan", "task", "my", "for"}
        terms = [word for word in re.findall(r"[a-z]{3,}", lower) if word not in stop_words]
        if terms:
            named = [row for row in rows if any(term in (row["title"] + " " + row["detail"] + " " + row["evidence"]).casefold() for term in terms)]
            rows = named
        if old_day is not None:
            rows = [row for row in rows if row["recurrence_rule"] == "FREQ=MONTHLY;BYMONTHDAY={}".format(old_day)]
        if len(rows) != 1:
            if rows:
                titles = ", ".join(row["title"] for row in rows)
                return {"type": "loop_update_needs_detail", "matches": [dict(row) for row in rows],
                        "message": "I found more than one matching commitment ({0}). Tell me which one to change; nothing was updated.".format(titles)}
            return {"type": "loop_update_not_found", "message": "I couldn't match that edit to an open commitment. Tell me which saved item to change; I did not create a new loop."}

        row = rows[0]
        today = date.today()
        if new_day is not None and (not row["recurrence_rule"] or row["recurrence_rule"].startswith("FREQ=MONTHLY;")):
            due_date = _next_month_day(new_day, today)
            rule = "FREQ=MONTHLY;BYMONTHDAY={}".format(new_day)
            detail = "Repeats monthly on day {}.".format(new_day)
        elif weekday_match:
            weekday = weekday_match.group(1)
            weekday_index = {name.casefold(): index for index, name in enumerate(calendar.day_name)}[weekday]
            due_date = today + timedelta(days=(weekday_index - today.weekday()) % 7)
            rule = "FREQ=WEEKLY;BYDAY={}".format(weekday[:2].upper())
            detail = "Repeats every {}.".format(weekday.title())
        else:
            due_date = requested_date or date(today.year, today.month, min(new_day, calendar.monthrange(today.year, today.month)[1]))
            if due_date < today:
                due_date = _next_month_day(new_day, today)
            rule = None
            detail = "Updated at the user's request."
        evidence = json_value(row["evidence"], []) or []
        evidence.append({"source": "Live Assistant", "quote": user_text})
        due_label = due_date.isoformat()
        db.execute(
            "UPDATE loops SET due_at=?,recurrence_rule=?,detail=?,evidence=?,updated_at=? WHERE id=?",
            (due_label, rule, detail,
             json.dumps(evidence, ensure_ascii=False), now_iso(), row["id"]),
        )
        db.execute("INSERT INTO activity(id,event_type,detail,created_at) VALUES(?,?,?,?)",
                   (str(uuid4()), "loop_updated", "Updated schedule: {} to {}".format(row["title"], due_label), now_iso()))

    return {"type": "loop_updated", "loop_id": row["id"], "title": row["title"], "due_at": due_label,
            "recurrence_rule": rule, "message": "Updated '{}'. Next date: {}.".format(row["title"], due_label)}


def _handle_schedule_question(user_text: str, session_id: str | None) -> dict[str, Any] | None:
    if not _is_schedule_question(user_text):
        return None
    topic_text = user_text.casefold()
    # Resolve short follow-ups such as “when will I go?” against prior user turns.
    topic_words = re.findall(r"[a-z0-9]+", topic_text)
    ignored = {"when", "do", "will", "should", "can", "am", "i", "we", "you", "is", "was", "the", "a", "an", "to", "on", "at", "for", "my", "our", "need", "have", "go", "get", "does", "did", "please", "what", "date", "time", "scheduled", "supposed"}
    terms = [word for word in topic_words if word not in ignored and len(word) > 1]
    if not terms and session_id:
        with connect() as db:
            previous = db.execute("SELECT content FROM chat_messages WHERE session_id=? AND role='user' ORDER BY created_at DESC,rowid DESC LIMIT 12", (session_id,)).fetchall()
        for item in previous:
            if not _is_schedule_question(item["content"]):
                continue
            prior_terms = [word for word in re.findall(r"[a-z0-9]+", item["content"].casefold()) if word not in ignored and len(word) > 1]
            if prior_terms:
                terms = prior_terms
                break
    with connect() as db:
        if terms:
            clauses = " OR ".join("(lower(title) LIKE ? OR lower(detail) LIKE ? OR lower(evidence) LIKE ?)" for _ in terms)
            args = [pattern for term in terms for pattern in (f"%{term}%", f"%{term}%", f"%{term}%")]
            rows = db.execute(f"SELECT id,title,due_at,recurrence_rule,detail FROM loops WHERE status='open' AND ({clauses}) ORDER BY due_at IS NULL,due_at,created_at DESC LIMIT 10", args).fetchall()
        else:
            rows = db.execute("SELECT id,title,due_at,recurrence_rule,detail FROM loops WHERE status='open' ORDER BY due_at IS NULL,due_at,created_at DESC LIMIT 5").fetchall()
    if not rows:
        return {"type": "memory_schedule_lookup", "matches": [],
                "message": "I couldn't find a saved walk or matching plan in Threadline memory. No connected calendar was checked."}
    answers = []
    for row in rows:
        if row["due_at"]:
            timing = f"next date is {row['due_at']}"
            if row["recurrence_rule"]:
                timing += f" (repeats: {row['recurrence_rule']})"
        else:
            timing = "no date or time is recorded"
        answers.append(f"‘{row['title']}’: {timing}")
    return {"type": "memory_schedule_lookup", "matches": [dict(row) for row in rows],
            "message": "From your saved memory: " + "; ".join(answers) + "."}


def _execute_agentic_action(user_text: str, context: dict[str, Any], request_id: str | None = None,
                            session_id: str | None = None) -> dict[str, Any] | None:
    """Detect and execute autonomous actions requested by user via voice or chat."""
    lower = user_text.lower().strip()

    connector_patterns = {
        "GitHub": (r"\bgithub\b", r"\bpull request\b"),
        "Google Workspace": (r"\bgoogle\b", r"\bdrive\b", r"\bspreadsheet\b"),
        "Slack": (r"\bslack\b",),
        "filesystem": (r"\bread file\b", r"\blist files\b", r"\blist directory\b"),
        "database": (r"\bquery database\b", r"\bsql query\b", r"\binspect schema\b"),
        "web search": (r"\bsearch web\b", r"\bweb search\b", r"\bbrowse web\b", r"\blook up online\b"),
        "WhatsApp": (r"\bwhatsapp\b",),
        "calendar": (r"\b(google calendar|outlook calendar|sync (?:my )?calendar)\b",),
        "desktop/game control": (r"\b(play|game|chess|control my computer|click on my screen)\b",),
    }
    requested_connector = next((label for label, patterns in connector_patterns.items()
                                if any(re.search(pattern, lower) for pattern in patterns)), None)
    if requested_connector:
        active_tools = [tool for tool in get_all_available_tools()
                        if tool.get("category") == "mcp_connector" and tool.get("enabled")
                        and (requested_connector.casefold() in tool.get("connector_name", "").casefold()
                             or requested_connector.casefold() in tool.get("name", "").casefold())]
        if not active_tools:
            return {"type": "connector_unconfigured", "message":
                    f"No verified {requested_connector} connector is available. Add a real MCP server in Connector Studio and complete its handshake first. No message, calendar event, game move, or external action was performed."}
        # Let the model choose only from the tool schemas returned by the live MCP handshake.
        return None

    deleted = _handle_loop_deletion(user_text)
    if deleted:
        return deleted

    listed = _handle_loop_list_question(user_text)
    if listed:
        return listed

    updated = _handle_loop_schedule_update(user_text, session_id)
    if updated:
        return updated

    lookup = _handle_schedule_question(user_text, session_id)
    if lookup:
        return lookup

    contextual_save = _handle_contextual_save(user_text, session_id, request_id)
    if contextual_save:
        return contextual_save

    # 1. Explicit task/event capture is handled locally and persisted in SQLite.
    capture = _capture_chat_commitment(user_text, request_id)
    if capture:
        return capture

    # 2. Scam triage
    if re.search(r"\b(is this a scam|suspicious message|check this text|check this email|scam check)\b", lower):
        scam_res = inspect_message(user_text)
        return {
            "type": "scam_triaged",
            "score": scam_res["score"],
            "band": scam_res["band"],
            "signals": [s["label"] for s in scam_res["signals"]],
            "advice": scam_res["advice"][:2],
            "message": f"Scam triage complete: Score {scam_res['score']}/100 ({scam_res['band'].upper()}). Found {len(scam_res['signals'])} urgency/pressure signals."
        }

    # 3. Email / Reply Drafting
    if re.search(r"\b(draft (?:a |an )?(?:reply|email|message|note)|write an email to|prepare a reply)\b", lower):
        # Extract recipient or topic
        subject_hint = "Follow-up"
        m = re.search(r"(?:draft (?:a |an )?(?:reply|email|message) (?:to|for|about)|write an email to)\s+(.+)", lower)
        if m:
            subject_hint = m.group(1).strip(" .?!")

        draft_content = f"Hi,\n\nFollowing up regarding {subject_hint}. Please let me know how you would like to proceed.\n\nBest regards,"
        action_id = "act_live_" + uuid4().hex[:8]
        t_now = now_iso()

        # Check Conformal Risk Control & Preference Model
        feats = extract_features("draft_reply", {"content": draft_content}, life_area="work")
        pref_pred = predict_approval(feats)
        gate_eval = evaluate_conformal_gate("draft_reply", pref_pred["predicted_prob"])

        with connect() as db:
            db.execute(
                """INSERT INTO actions(id, action_type, title, payload, status, created_at)
                   VALUES(?, 'draft_reply', ?, ?, 'pending', ?)""",
                (action_id, f"Draft: {subject_hint.capitalize()}", json.dumps({"draft": draft_content, "hint": subject_hint}), t_now)
            )

        return {
            "type": "draft_created",
            "action_id": action_id,
            "title": f"Draft for {subject_hint}",
            "draft": draft_content,
            "conformal_gate": gate_eval["status"],
            "can_auto_execute": gate_eval["auto_execute"],
            "message": f"I've prepared a draft for {subject_hint}. It is saved in your Action Queue for approval."
        }

    # 4. Schedule / Horizon query
    if re.search(r"\b(what('?s| do i have) (?:due|on|scheduled|up next|tomorrow|today|this week)|schedule review|my workload|horizon)\b", lower):
        horizon = simulate_forward_horizon()
        loops = context.get("open_loops", [])
        return {
            "type": "schedule_briefing",
            "open_count": len(loops),
            "recommendation": horizon.get("morning_recommendation", "Workload is balanced."),
            "bottlenecks": horizon.get("bottlenecks", []),
            "message": f"You have {len(loops)} active commitments. {horizon.get('morning_recommendation', 'Everything is steady.')}"
        }

    return None


def _workflow_request(message: str) -> tuple[str, bool] | None:
    """Recognize a direct request to create or revise a reusable workflow/skill."""
    text = re.sub(r"\s+", " ", message).strip()
    if not re.search(r"\b(create|build|make|design|generate|revise|update)\b", text, re.I):
        return None
    if not re.search(r"\b(workflow|skill|automation|agent workflow|agent)\b", text, re.I):
        return None
    name_match = re.search(r"\b(?:called|named)\s+['\"]?([^'\".!?]{2,80})", text, re.I)
    name = name_match.group(1).strip() if name_match else "Chat-created skill"
    return name[:100], True


def _external_task_label(message: str) -> str | None:
    """Identify common third-party/device tasks that must be compiled via MCP approval."""
    text = message.casefold()
    if re.search(r"\b(whatsapp|telegram|slack|send (?:a )?message|text (?:him|her|them|me))\b", text):
        return "messaging"
    if re.search(r"\b(google calendar|outlook calendar|sync (?:my )?calendar)\b", text):
        return "calendar"
    if re.search(r"\b(play|game|chess|game move|move in)\b", text):
        return "game or desktop control"
    if re.search(r"\b(github|pull request|google docs|google drive|slack|search web|web search|read file|list files|query database|sql query)\b", text):
        return "connected MCP action"
    return None


@router.post("/chat")
def live_chat_interaction(body: LiveChatRequest):
    session_id = body.session_id
    now = now_iso()
    with connect() as db:
        if session_id:
            exists = db.execute("SELECT id FROM chat_sessions WHERE id=?", (session_id,)).fetchone()
            if not exists:
                raise HTTPException(404, "Chat session not found. Start a new conversation and retry.")
        else:
            session_id = "chat_" + uuid4().hex[:16]
            db.execute("INSERT INTO chat_sessions(id,title,created_at,updated_at) VALUES(?,?,?,?)",
                       (session_id, "New conversation", now, now))
        if body.request_id:
            cached = db.execute("SELECT action_json FROM chat_messages WHERE session_id=? AND request_id=? AND role='assistant'", (session_id, body.request_id)).fetchone()
            if cached:
                result = json_value(cached["action_json"], {}) or {}
                return {**result, "session_id": session_id, "replayed": True}
    body.session_id = session_id
    _persist_chat_message(session_id, "user", body.message, body.request_id)
    result = _process_live_chat(body)
    _persist_chat_message(session_id, "assistant", result.get("reply", ""), body.request_id,
                          result.get("model_used"), result)
    result["session_id"] = session_id
    return result


def _process_live_chat(body: LiveChatRequest):
    """Universal Conversational & Voice Interaction Endpoint.
    Acts as the single point of entry, dispatching across all 5 Sovereign pillars."""
    workflow_request = _workflow_request(body.message)
    external_task = _external_task_label(body.message)
    if external_task and not workflow_request:
        terms = {"messaging": ("whatsapp", "telegram", "slack", "message", "messag", "send"),
                 "calendar": ("calendar", "event", "schedule"),
                 "game or desktop control": ("game", "chess", "desktop", "computer", "playwright"),
                 "connected MCP action": ("",)}[external_task]
        candidates = [tool for tool in get_all_available_tools()
                      if tool.get("category") == "mcp_connector" and tool.get("enabled")
                      and any(term in (tool.get("connector_name", "") + " " + tool.get("name", "")).casefold()
                              for term in terms)]
        if not candidates:
            detail = f"No verified MCP connector is available for {external_task}. Configure a real server in Connector Studio first; no external action was performed."
            return {"reply": detail, "voice_summary": detail, "action_executed": {"type": "connector_unconfigured", "message": detail},
                    "model_used": "Threadline connector preflight", "suggestions": ["Open Connector Studio", "Describe a local task"]}
        workflow_request = ("Chat-created " + external_task + " skill", True)
    if workflow_request:
        name, save_as_skill = workflow_request
        try:
            preview = compile_preview(CompilePreviewRequest(
                request=body.message, name=name, save_as_skill=save_as_skill,
            ))
            return {
                "reply": "I prepared the workflow from your message. Review the exact redacted request below and confirm before it is sent to Nebius. After it is compiled, the workflow will be saved locally for inspection.",
                "voice_summary": "I prepared a workflow. Review and confirm the request in chat.",
                "action_executed": {"type": "workflow_compile_preview", **preview},
                "model_used": "Threadline workflow compiler preflight",
                "suggestions": ["Create another workflow", "Show my open commitments"],
            }
        except HTTPException as exc:
            detail = exc.detail if isinstance(exc.detail, str) else "Workflow preview could not be created."
            return {"reply": detail, "voice_summary": detail, "action_executed": None,
                    "model_used": "Threadline workflow compiler", "suggestions": ["Show my open commitments"]}

    context = get_user_context_snapshot()
    action_result = _execute_agentic_action(body.message, context, body.request_id, body.session_id)

    # If action was taken directly
    if action_result:
        reply_text = action_result["message"]
        if action_result.get("type") == "draft_created":
            reply_text += f"\n\n```text\n{action_result['draft']}\n```"

        voice_text = re.sub(r"```[\s\S]*?```", "", reply_text).strip()

        return {
            "reply": reply_text,
            "voice_summary": voice_text,
            "action_executed": action_result,
            "model_used": "Threadline Sovereign Substrate",
            "suggestions": ["Show my open commitments", "When is my next walk?", "Delete a mistaken commitment"]
        }

    # Chat never silently sends user text, history, or memory to a remote model.
    # Nemotron is reached only through an explicit preview/confirm workflow or scan.
    lower = body.message.lower()
    if any(greet in lower for greet in ["hello", "hi", "hey", "good morning", "good afternoon"]):
        reply = (
            f"Hello! I'm your Sovereign Delegate. You have {len(context['open_loops'])} open loop(s) currently tracked, "
            f"and your workload for this week is {context['horizon_summary'].lower()}. What would you like to work on or capture?"
        )
    elif "status" in lower or "who are you" in lower or "what can you do" in lower:
        reply = (
            "I'm Threadline. I can save commitments from chat, review the local open-loop list, prepare workflow previews, and triage suspicious text locally. "
            "Configured integrations are only available after their MCP server passes a real connection check."
        )
    else:
        reply = (
            "I haven't saved that as a commitment. Say 'yes' or 'save it' and I'll save this commitment; "
            f"say 'no' to leave it out. Your local memory has {len(context['open_loops'])} open commitment(s)."
        )

    return {
        "reply": reply,
        "voice_summary": reply,
        "action_executed": None,
        "model_used": "Threadline Local Intelligence",
        "suggestions": ["Show my open commitments", "When is my next walk?", "Create a workflow for a repeated task"]
    }
