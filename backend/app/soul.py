"""Soul: a single free-form user profile file injected into every prompt."""

from __future__ import annotations

from datetime import datetime, timezone

from app.config import get_settings

MAX_SOUL_BYTES = 20 * 1024


def _soul_path():
    return get_settings().data_dir / "soul.md"


def load_soul_text() -> str:
    path = _soul_path()
    if not path.exists():
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def save_soul_text(text: str) -> dict:
    encoded = text.encode("utf-8")
    if len(encoded) > MAX_SOUL_BYTES:
        raise ValueError(f"soul 内容超过 {MAX_SOUL_BYTES} 字节上限。")
    path = _soul_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return read_soul()


def read_soul() -> dict:
    path = _soul_path()
    text = load_soul_text()
    updated_at = None
    if path.exists():
        try:
            mtime = path.stat().st_mtime
            updated_at = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()
        except OSError:
            pass
    return {
        "content": text,
        "updated_at": updated_at,
        "bytes": len(text.encode("utf-8")),
        "max_bytes": MAX_SOUL_BYTES,
    }
