"""Skills CRUD + install endpoints."""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.skills.fetcher import FetchError, fetch_skill_bundle
from app.skills.loader import (
    SkillError,
    delete_skill,
    get_skill_record,
    list_skill_records,
    load_skill_manifest,
    load_skill_prompt,
    save_skill,
    set_skill_enabled,
    sync_local_skills,
    update_skill,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/skills", tags=["skills"])


class SkillSummary(BaseModel):
    name: str
    description: str
    source: str
    source_url: str | None = None
    enabled: bool
    status: str
    installed_at: str
    updated_at: str


class SkillDetail(SkillSummary):
    prompt: str
    manifest: dict


class InstallRequest(BaseModel):
    url: str = Field(min_length=1)
    overwrite: bool = False
    rename_to: str | None = None


class PatchRequest(BaseModel):
    enabled: bool | None = None
    description: str | None = None
    prompt: str | None = None


def _to_summary(record: dict) -> SkillSummary:
    return SkillSummary(**record)


def _to_detail(record: dict) -> SkillDetail:
    prompt = load_skill_prompt(record["name"]) or ""
    manifest = load_skill_manifest(record["name"]) or {}
    return SkillDetail(**record, prompt=prompt, manifest=manifest)


@router.get("", response_model=list[SkillSummary])
async def list_skills() -> list[SkillSummary]:
    return [_to_summary(r) for r in list_skill_records()]


@router.get("/{name}", response_model=SkillDetail)
async def get_skill(name: str) -> SkillDetail:
    record = get_skill_record(name)
    if not record:
        raise HTTPException(status_code=404, detail=f"skill not found: {name}")
    return _to_detail(record)


@router.post("/install", response_model=SkillDetail)
async def install_skill(req: InstallRequest) -> SkillDetail:
    try:
        bundle = await fetch_skill_bundle(req.url)
    except FetchError as e:
        raise HTTPException(status_code=400, detail={"error": e.code, "message": e.message})

    try:
        record = save_skill(
            bundle.skill_md_text,
            source="url",
            source_url=bundle.canonical_url,
            allow_overwrite=req.overwrite,
            override_name=req.rename_to,
            extra_files=bundle.extra_files or None,
        )
    except SkillError as e:
        if e.code == "SKILL_EXISTS":
            raise HTTPException(
                status_code=409,
                detail={
                    "error": "SKILL_EXISTS",
                    "message": e.message,
                    "existing": e.existing,
                },
            )
        raise HTTPException(status_code=400, detail={"error": e.code, "message": e.message})

    return _to_detail(record)


@router.patch("/{name}", response_model=SkillDetail)
async def patch_skill(name: str, req: PatchRequest) -> SkillDetail:
    record = get_skill_record(name)
    if not record:
        raise HTTPException(status_code=404, detail=f"skill not found: {name}")

    is_builtin = record["source"] == "builtin"

    try:
        if req.enabled is not None:
            record = set_skill_enabled(name, req.enabled)
        if req.description is not None or req.prompt is not None:
            if is_builtin:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "error": "BUILTIN_READONLY",
                        "message": "内置 skill 只允许启停，不能修改 description / prompt。",
                    },
                )
            record = update_skill(name, description=req.description, prompt=req.prompt)
    except SkillError as e:
        raise HTTPException(status_code=400, detail={"error": e.code, "message": e.message})

    return _to_detail(record)


@router.post("/rescan")
async def rescan_skills() -> dict:
    """Re-scan data_dir/skills/*/SKILL.md and reconcile the DB.

    Useful after hand-copying a skill directory into data_dir/skills without
    restarting the backend.
    """
    stats = sync_local_skills()
    return {"status": "ok", **stats}


@router.delete("/{name}")
async def delete_skill_route(name: str) -> dict[str, str]:
    try:
        delete_skill(name)
    except SkillError as e:
        if e.code == "NOT_FOUND":
            raise HTTPException(status_code=404, detail=e.message)
        if e.code == "BUILTIN_PROTECTED":
            raise HTTPException(status_code=400, detail={"error": e.code, "message": e.message})
        raise HTTPException(status_code=400, detail={"error": e.code, "message": e.message})
    return {"status": "deleted"}
