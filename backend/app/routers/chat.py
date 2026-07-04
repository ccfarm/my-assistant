"""Chat SSE endpoint."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessageChunk, HumanMessage, ToolMessage
from pydantic import BaseModel, Field

from app.config import get_settings
from app.db import get_conn, init_db, utcnow_iso
from app.graph import get_graph
from app.routers.sessions import (
    schedule_title_generation,
    session_needs_title,
    touch_session,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1)


def _sse(event: str, data: dict | str) -> bytes:
    payload = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n".encode()


def _upsert_session(session_id: str) -> None:
    """Insert or reactivate a session."""
    init_db()
    with get_conn() as conn:
        now = utcnow_iso()
        today = now[:10]
        conn.execute(
            """
            INSERT INTO sessions (id, title, created_date, updated_at, deleted)
            VALUES (?, NULL, ?, ?, 0)
            ON CONFLICT(id) DO UPDATE SET updated_at = excluded.updated_at, deleted = 0
            """,
            (session_id, today, now),
        )
        conn.commit()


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


async def _stream(session_id: str, message: str) -> AsyncIterator[bytes]:
    graph = await get_graph()
    config = {"configurable": {"thread_id": session_id}}
    inputs = {"messages": [HumanMessage(content=message)]}

    yield _sse("start", {"session_id": session_id})
    seen_tool_calls: set[str] = set()
    try:
        async for msg, _meta in graph.astream(inputs, config=config, stream_mode="messages"):
            if isinstance(msg, AIMessageChunk):
                if msg.content:
                    yield _sse("token", {"content": _content_text(msg.content)})
                for tc in getattr(msg, "tool_calls", None) or []:
                    tc_id = tc.get("id") or tc.get("name", "")
                    if tc_id and tc_id not in seen_tool_calls:
                        seen_tool_calls.add(tc_id)
                        yield _sse(
                            "tool_call",
                            {
                                "id": tc_id,
                                "name": tc.get("name"),
                                "args": tc.get("args"),
                            },
                        )
            elif isinstance(msg, ToolMessage):
                yield _sse(
                    "tool_result",
                    {
                        "id": msg.tool_call_id,
                        "name": msg.name,
                        "content": _content_text(msg.content),
                    },
                )
        yield _sse("end", {"session_id": session_id})
    except Exception as e:  # noqa: BLE001
        logger.exception("chat stream error")
        yield _sse("error", {"message": str(e)})
    finally:
        touch_session(session_id)


@router.post("/stream")
async def chat_stream(req: ChatRequest) -> StreamingResponse:
    settings = get_settings()
    if not settings.deepseek_api_key:
        raise HTTPException(
            status_code=400,
            detail="DEEPSEEK_API_KEY 未配置。请在 backend/.env 中设置后重启服务。",
        )
    _upsert_session(req.session_id)
    if session_needs_title(req.session_id):
        schedule_title_generation(req.session_id, req.message)
    return StreamingResponse(
        _stream(req.session_id, req.message),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
