"""LangChain tool: install a Skill from a GitHub / raw URL."""

from __future__ import annotations

import logging

from langchain_core.tools import tool

from app.skills.fetcher import FetchError, fetch_skill_bundle
from app.skills.loader import SkillError, save_skill

logger = logging.getLogger(__name__)


@tool("install_skill_from_url", parse_docstring=True)
async def install_skill_from_url(url: str) -> dict:
    """Install a Skill from a GitHub or raw SKILL.md URL.

    Use this when the user asks to install / add / register a skill and gives you a URL.
    If the URL points to a GitHub directory (or a SKILL.md inside one), the entire
    directory is downloaded so that scripts/references/assets bundled next to
    SKILL.md are preserved.

    Supported URL forms:
    - https://github.com/owner/repo/tree/<branch>/<subdir>
    - https://github.com/owner/repo/blob/<branch>/<subdir>/SKILL.md
    - https://raw.githubusercontent.com/owner/repo/<branch>/<subdir>/SKILL.md

    Args:
        url: The URL that points to a SKILL.md file (or a directory containing one).
    """
    try:
        bundle = await fetch_skill_bundle(url)
    except FetchError as e:
        return {"error": e.code, "message": e.message}

    try:
        record = save_skill(
            bundle.skill_md_text,
            source="url",
            source_url=bundle.canonical_url,
            allow_overwrite=False,
            extra_files=bundle.extra_files or None,
        )
    except SkillError as e:
        if e.code == "SKILL_EXISTS":
            return {
                "error": "SKILL_EXISTS",
                "message": e.message,
                "existing": e.existing,
            }
        return {"error": e.code, "message": e.message}

    return {
        "name": record["name"],
        "description": record["description"],
        "source": record["source"],
        "source_url": record["source_url"],
        "status": record["status"],
        "enabled": record["enabled"],
        "extra_files": sorted(bundle.extra_files.keys()),
        "preview": _preview(bundle.skill_md_text),
    }


def _preview(text: str, limit: int = 400) -> str:
    body = text.strip()
    if len(body) <= limit:
        return body
    return body[:limit] + "..."
