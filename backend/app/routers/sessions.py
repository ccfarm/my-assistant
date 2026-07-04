"""Session CRUD + message replay."""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from pydantic import BaseModel

from app.db import get_conn, init_db, utcnow_iso
from app.graph import get_graph, get_llm

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


class SessionSummary(BaseModel):
    id: str
    title: str | None
    created_date: str
    updated_at: str


class SessionCreated(BaseModel):
    id: str
    created_date: str


class MessageOut(BaseModel):
    role: str
    content: str
    tool_calls: list[dict[str, Any]] | None = None
    tool_name: str | None = None


def _row_to_summary(row) -> SessionSummary:
    return SessionSummary(
        id=row["id"],
        title=row["title"],
        created_date=row["created_date"],
        updated_at=row["updated_at"],
    )


@router.post("", response_model=SessionCreated)
async def create_session() -> SessionCreated:
    init_db()
    sid = uuid.uuid4().hex
    today = date.today().isoformat()
    now = utcnow_iso()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO sessions (id, title, created_date, updated_at, deleted) VALUES (?, NULL, ?, ?, 0)",
            (sid, today, now),
        )
        conn.commit()
    return SessionCreated(id=sid, created_date=today)


@router.get("", response_model=list[SessionSummary])
async def list_sessions() -> list[SessionSummary]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, title, created_date, updated_at FROM sessions WHERE deleted = 0 ORDER BY updated_at DESC"
        ).fetchall()
    return [_row_to_summary(r) for r in rows]


@router.delete("/{session_id}")
async def delete_session(session_id: str) -> dict[str, str]:
    init_db()
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE sessions SET deleted = 1, updated_at = ? WHERE id = ? AND deleted = 0",
            (utcnow_iso(), session_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="session not found")
    return {"status": "deleted"}


def _message_to_out(msg) -> MessageOut | None:
    if isinstance(msg, SystemMessage):
        return None
    if isinstance(msg, HumanMessage):
        return MessageOut(role="user", content=_content_text(msg.content))
    if isinstance(msg, AIMessage):
        tool_calls = None
        if getattr(msg, "tool_calls", None):
            tool_calls = [
                {"name": tc.get("name"), "args": tc.get("args")}
                for tc in msg.tool_calls
            ]
        return MessageOut(
            role="assistant",
            content=_content_text(msg.content),
            tool_calls=tool_calls,
        )
    if isinstance(msg, ToolMessage):
        return MessageOut(
            role="tool",
            content=_content_text(msg.content),
            tool_name=getattr(msg, "name", None),
        )
    return None


def _content_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and part.get("type") == "text":
                parts.append(part.get("text", ""))
        return "".join(parts)
    return str(content)


@router.get("/{session_id}/messages", response_model=list[MessageOut])
async def get_messages(session_id: str) -> list[MessageOut]:
    init_db()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM sessions WHERE id = ? AND deleted = 0", (session_id,)
        ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="session not found")

    graph = await get_graph()
    config = {"configurable": {"thread_id": session_id}}
    state = await graph.aget_state(config)
    messages = state.values.get("messages", []) if state and state.values else []
    return [m for m in (_message_to_out(msg) for msg in messages) if m is not None]


TITLE_PROMPT = (
    "根据下面这条用户消息，生成一个不超过 12 个字的会话标题（中文优先，不带引号、不带标点）：\n\n"
)


async def _generate_title(session_id: str, first_user_message: str) -> None:
    try:
        llm = get_llm()
        prompt = TITLE_PROMPT + first_user_message[:400]
        resp = await llm.ainvoke(prompt)
        raw = _content_text(resp.content).strip().strip('"').strip("《》").strip("「」")
        title: str | None = raw.splitlines()[0][:24] if raw else None
        if not title:
            return
        with get_conn() as conn:
            conn.execute(
                "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ? AND (title IS NULL OR title = '')",
                (title, utcnow_iso(), session_id),
            )
            conn.commit()
    except Exception:
        logger.exception("failed to generate session title")


def schedule_title_generation(session_id: str, first_user_message: str) -> None:
    asyncio.create_task(_generate_title(session_id, first_user_message))


def touch_session(session_id: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE sessions SET updated_at = ? WHERE id = ?",
            (utcnow_iso(), session_id),
        )
        conn.commit()


def session_needs_title(session_id: str) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT title FROM sessions WHERE id = ? AND deleted = 0", (session_id,)
        ).fetchone()
    if not row:
        return False
    return not row["title"]
