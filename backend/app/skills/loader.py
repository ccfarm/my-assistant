"""Skill storage layer: frontmatter parsing, SQLite CRUD, on-disk SKILL.md."""

from __future__ import annotations

import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from app.config import get_settings
from app.db import get_conn, init_db

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)

BUILTIN_DIR = Path(__file__).resolve().parent / "builtin"


class SkillError(Exception):
    """Raised when SKILL.md validation fails."""

    def __init__(self, code: str, message: str, existing: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.existing = existing


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _skills_root() -> Path:
    root = get_settings().data_dir / "skills"
    root.mkdir(parents=True, exist_ok=True)
    return root


def parse_skill_markdown(text: str) -> tuple[dict[str, Any], str]:
    """Parse a SKILL.md payload into (manifest, prompt_body)."""
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise SkillError(
            "INVALID_FORMAT",
            "SKILL.md 必须以 YAML frontmatter 开头（--- ... ---）。",
        )
    try:
        manifest = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError as e:
        raise SkillError("INVALID_YAML", f"frontmatter 解析失败：{e}") from e
    if not isinstance(manifest, dict):
        raise SkillError("INVALID_YAML", "frontmatter 必须是 key/value 结构。")

    name = str(manifest.get("name", "")).strip()
    description = str(manifest.get("description", "")).strip()
    if not name:
        raise SkillError("MISSING_NAME", "SKILL.md 缺少 name 字段。")
    if not NAME_RE.match(name):
        raise SkillError(
            "INVALID_NAME",
            "name 必须由小写字母、数字、短横线组成，且以字母/数字开头（≤64 字符）。",
        )
    if not description:
        raise SkillError("MISSING_DESCRIPTION", "SKILL.md 缺少 description 字段。")

    prompt = match.group(2).strip()
    if not prompt:
        raise SkillError("MISSING_PROMPT", "SKILL.md 正文不能为空。")

    manifest["name"] = name
    manifest["description"] = description
    return manifest, prompt


def _sanitize_manifest(manifest: dict[str, Any], source: str) -> dict[str, Any]:
    """User-installed skills cannot declare tools; force-empty the field."""
    clean = dict(manifest)
    if source != "builtin":
        clean["tools"] = []
    return clean


def _row_to_dict(row) -> dict[str, Any]:
    return {
        "name": row["name"],
        "description": row["description"],
        "source": row["source"],
        "source_url": row["source_url"],
        "enabled": bool(row["enabled"]),
        "status": row["status"],
        "installed_at": row["installed_at"],
        "updated_at": row["updated_at"],
    }


def get_skill_record(name: str) -> dict[str, Any] | None:
    init_db()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM skills WHERE name = ?", (name,)).fetchone()
    return _row_to_dict(row) if row else None


def list_skill_records() -> list[dict[str, Any]]:
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM skills ORDER BY installed_at ASC"
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def load_skill_prompt(name: str) -> str | None:
    """Read the raw SKILL.md body (post-frontmatter) from disk."""
    path = _skills_root() / name / "SKILL.md"
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    try:
        _manifest, prompt = parse_skill_markdown(text)
    except SkillError:
        return None
    return prompt


def load_skill_manifest(name: str) -> dict[str, Any] | None:
    path = _skills_root() / name / "SKILL.md"
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8")
    try:
        manifest, _prompt = parse_skill_markdown(text)
    except SkillError:
        return None
    return manifest


def load_active_skills() -> list[dict[str, Any]]:
    """Return active + enabled skills with their prompt body inlined."""
    init_db()
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT name, description FROM skills WHERE enabled = 1 AND status = 'active'"
        ).fetchall()
    out: list[dict[str, Any]] = []
    for row in rows:
        prompt = load_skill_prompt(row["name"])
        if prompt is None:
            continue
        out.append(
            {"name": row["name"], "description": row["description"], "prompt": prompt}
        )
    return out


_UNSAFE_PATH_RE = re.compile(r"(^|/)\.\.?(/|$)")


def _validate_extra_path(rel_path: str) -> None:
    """Reject absolute / traversal / dotfile paths."""
    if not rel_path or rel_path.startswith("/"):
        raise SkillError("INVALID_PATH", f"非法附加文件路径：{rel_path!r}")
    if _UNSAFE_PATH_RE.search(rel_path):
        raise SkillError("INVALID_PATH", f"路径含 . 或 .. 段：{rel_path!r}")
    for segment in rel_path.split("/"):
        if not segment or segment.startswith("."):
            raise SkillError("INVALID_PATH", f"含空段或隐藏段：{rel_path!r}")


def save_skill(
    raw_text: str,
    source: str,
    source_url: str | None,
    allow_overwrite: bool = False,
    override_name: str | None = None,
    extra_files: dict[str, bytes] | None = None,
) -> dict[str, Any]:
    """Parse + validate + persist a SKILL.md (and any bundled sibling files).

    Raises SkillError("SKILL_EXISTS", ...) if the name is taken and
    allow_overwrite is False.
    """
    manifest, prompt = parse_skill_markdown(raw_text)
    if override_name:
        if not NAME_RE.match(override_name):
            raise SkillError("INVALID_NAME", "重命名非法。")
        manifest["name"] = override_name
    manifest = _sanitize_manifest(manifest, source)
    name = manifest["name"]

    if extra_files:
        for p in extra_files:
            _validate_extra_path(p)

    existing = get_skill_record(name)
    if existing and not allow_overwrite:
        raise SkillError(
            "SKILL_EXISTS",
            f"同名 skill 已存在：{name}",
            existing=existing,
        )

    # Rebuild SKILL.md so that on-disk content matches sanitized manifest.
    normalized = _serialize_skill_markdown(manifest, prompt)
    skill_dir = _skills_root() / name
    if allow_overwrite and skill_dir.exists():
        # Clean out stale bundle files from prior install.
        shutil.rmtree(skill_dir, ignore_errors=True)
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(normalized, encoding="utf-8")

    if extra_files:
        for rel_path, body in extra_files.items():
            target = skill_dir / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)

    now = _utcnow()
    init_db()
    with get_conn() as conn:
        if existing:
            conn.execute(
                """
                UPDATE skills
                   SET description = ?, source = ?, source_url = ?,
                       status = 'active', updated_at = ?
                 WHERE name = ?
                """,
                (manifest["description"], source, source_url, now, name),
            )
        else:
            conn.execute(
                """
                INSERT INTO skills
                    (name, description, source, source_url, enabled, status,
                     installed_at, updated_at)
                VALUES (?, ?, ?, ?, 1, 'active', ?, ?)
                """,
                (
                    name,
                    manifest["description"],
                    source,
                    source_url,
                    now,
                    now,
                ),
            )
        conn.commit()

    record = get_skill_record(name)
    assert record is not None
    return record


def _serialize_skill_markdown(manifest: dict[str, Any], prompt: str) -> str:
    """Rebuild SKILL.md text (frontmatter + body) with a stable field order."""
    ordered_keys = ["name", "description", "version", "source", "source_url", "triggers", "tools"]
    ordered: dict[str, Any] = {}
    for key in ordered_keys:
        if key in manifest and manifest[key] is not None:
            ordered[key] = manifest[key]
    # Preserve any extra fields the user included.
    for key, val in manifest.items():
        if key not in ordered:
            ordered[key] = val
    yaml_block = yaml.safe_dump(ordered, allow_unicode=True, sort_keys=False).strip()
    return f"---\n{yaml_block}\n---\n\n{prompt.strip()}\n"


def set_skill_enabled(name: str, enabled: bool) -> dict[str, Any]:
    record = get_skill_record(name)
    if not record:
        raise SkillError("NOT_FOUND", f"未找到 skill：{name}")
    with get_conn() as conn:
        conn.execute(
            "UPDATE skills SET enabled = ?, updated_at = ? WHERE name = ?",
            (1 if enabled else 0, _utcnow(), name),
        )
        conn.commit()
    updated = get_skill_record(name)
    assert updated is not None
    return updated


def update_skill(
    name: str,
    *,
    description: str | None = None,
    prompt: str | None = None,
) -> dict[str, Any]:
    """Update description and/or prompt body of a skill."""
    record = get_skill_record(name)
    if not record:
        raise SkillError("NOT_FOUND", f"未找到 skill：{name}")

    manifest = load_skill_manifest(name) or {"name": name, "description": record["description"]}
    current_prompt = load_skill_prompt(name) or ""

    if description is not None:
        stripped = description.strip()
        if not stripped:
            raise SkillError("MISSING_DESCRIPTION", "description 不能为空。")
        manifest["description"] = stripped
    if prompt is not None:
        stripped = prompt.strip()
        if not stripped:
            raise SkillError("MISSING_PROMPT", "prompt 不能为空。")
        current_prompt = stripped

    manifest = _sanitize_manifest(manifest, record["source"])
    (_skills_root() / name / "SKILL.md").write_text(
        _serialize_skill_markdown(manifest, current_prompt), encoding="utf-8"
    )

    with get_conn() as conn:
        conn.execute(
            "UPDATE skills SET description = ?, updated_at = ? WHERE name = ?",
            (manifest["description"], _utcnow(), name),
        )
        conn.commit()
    updated = get_skill_record(name)
    assert updated is not None
    return updated


def delete_skill(name: str) -> None:
    record = get_skill_record(name)
    if not record:
        raise SkillError("NOT_FOUND", f"未找到 skill：{name}")
    if record["source"] == "builtin":
        raise SkillError("BUILTIN_PROTECTED", "内置 skill 不可删除，只能禁用。")
    skill_dir = _skills_root() / name
    if skill_dir.exists():
        shutil.rmtree(skill_dir, ignore_errors=True)
    with get_conn() as conn:
        conn.execute("DELETE FROM skills WHERE name = ?", (name,))
        conn.commit()


def ensure_builtin_skills() -> None:
    """Seed all bundled SKILL.md files under app/skills/builtin/*."""
    if not BUILTIN_DIR.exists():
        return
    for skill_dir in sorted(BUILTIN_DIR.iterdir()):
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            continue
        try:
            text = skill_md.read_text(encoding="utf-8")
            manifest, _prompt = parse_skill_markdown(text)
        except SkillError:
            continue
        name = manifest["name"]
        if get_skill_record(name):
            continue
        try:
            save_skill(text, source="builtin", source_url=None, allow_overwrite=False)
        except SkillError:
            pass


def sync_local_skills() -> dict[str, int]:
    """Scan `data_dir/skills/*/SKILL.md` and reconcile with the DB.

    - Directories not in DB → insert with source="local", enabled=1.
    - Existing records with source="local" → refresh description/status; keep enabled flag.
    - Records with source="local" whose directory disappeared → mark status="missing".
    - Directories that clash with a non-local record are skipped.
    """
    init_db()
    root = _skills_root()
    stats = {"added": 0, "refreshed": 0, "missing": 0, "skipped": 0}
    seen_names: set[str] = set()

    for skill_dir in sorted(root.iterdir()):
        if not skill_dir.is_dir():
            continue
        skill_md = skill_dir / "SKILL.md"
        if not skill_md.is_file():
            continue
        try:
            text = skill_md.read_text(encoding="utf-8")
            manifest, _prompt = parse_skill_markdown(text)
        except SkillError:
            stats["skipped"] += 1
            continue

        name = manifest["name"]
        # dir name is authoritative for lookup: only accept if it matches frontmatter name.
        if skill_dir.name != name:
            stats["skipped"] += 1
            continue
        seen_names.add(name)

        existing = get_skill_record(name)
        now = _utcnow()
        with get_conn() as conn:
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO skills
                        (name, description, source, source_url, enabled, status,
                         installed_at, updated_at)
                    VALUES (?, ?, 'local', NULL, 1, 'active', ?, ?)
                    """,
                    (name, manifest["description"], now, now),
                )
                conn.commit()
                stats["added"] += 1
            elif existing["source"] == "local":
                conn.execute(
                    """
                    UPDATE skills
                       SET description = ?, status = 'active', updated_at = ?
                     WHERE name = ?
                    """,
                    (manifest["description"], now, name),
                )
                conn.commit()
                stats["refreshed"] += 1
            else:
                # name clash with builtin/url — leave the DB record alone.
                stats["skipped"] += 1

    # Flag local records whose directory was removed.
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT name FROM skills WHERE source = 'local' AND status = 'active'"
        ).fetchall()
        for row in rows:
            if row["name"] in seen_names:
                continue
            conn.execute(
                "UPDATE skills SET status = 'missing', updated_at = ? WHERE name = ?",
                (_utcnow(), row["name"]),
            )
            stats["missing"] += 1
        conn.commit()

    return stats
