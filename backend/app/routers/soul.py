"""Router for the user's soul (custom instructions)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.soul import MAX_SOUL_BYTES, read_soul, save_soul_text

router = APIRouter(prefix="/api/soul", tags=["soul"])


class SoulOut(BaseModel):
    content: str
    updated_at: str | None
    bytes: int
    max_bytes: int


class SoulUpdate(BaseModel):
    content: str = Field(..., max_length=MAX_SOUL_BYTES * 4)  # rough char cap


@router.get("", response_model=SoulOut)
async def get_soul() -> SoulOut:
    return SoulOut(**read_soul())


@router.put("", response_model=SoulOut)
async def put_soul(body: SoulUpdate) -> SoulOut:
    try:
        record = save_soul_text(body.content)
    except ValueError as e:
        raise HTTPException(status_code=400, detail={"error": "TOO_LARGE", "message": str(e)})
    return SoulOut(**record)
