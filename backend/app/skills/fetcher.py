"""Download a Skill from GitHub or a raw URL.

Two modes are supported:
- **File mode**: URL points to a single SKILL.md. Downloads just that file.
- **Directory mode**: URL points to a GitHub repo directory (or the SKILL.md
  inside one). Pulls the entire directory recursively via the GitHub Contents
  API so that scripts / references / assets bundled alongside SKILL.md come too.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx

FETCH_TIMEOUT_S = 15.0
MAX_FILE_BYTES = 100 * 1024
MAX_BUNDLE_BYTES = 1024 * 1024
MAX_FILES = 50
MAX_DEPTH = 4

GITHUB_HOSTS = {"github.com", "www.github.com"}
RAW_HOSTS = {"raw.githubusercontent.com"}
GITHUB_API = "https://api.github.com"

_UA = "my-assistant/skills-fetcher"


class FetchError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class SkillBundle:
    skill_md_text: str
    canonical_url: str
    extra_files: dict[str, bytes] = field(default_factory=dict)


def _parse_github_path(url: str) -> dict | None:
    """Extract owner/repo/branch/path from a github.com or raw.githubusercontent.com URL."""
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    parts = [p for p in parsed.path.split("/") if p]

    if host in GITHUB_HOSTS:
        if len(parts) < 4:
            return None
        owner, repo, marker = parts[0], parts[1], parts[2]
        if marker not in {"blob", "tree", "raw"}:
            return None
        branch = parts[3]
        remainder = parts[4:]
        return {
            "owner": owner,
            "repo": repo,
            "branch": branch,
            "path_parts": remainder,
            "marker": marker,
        }

    if host in RAW_HOSTS:
        if len(parts) < 3:
            return None
        owner, repo, branch = parts[0], parts[1], parts[2]
        remainder = parts[3:]
        return {
            "owner": owner,
            "repo": repo,
            "branch": branch,
            "path_parts": remainder,
            "marker": "raw",
        }

    return None


async def fetch_skill_bundle(url: str) -> SkillBundle:
    """Resolve a URL to a Skill bundle (SKILL.md + optional sibling files)."""
    url = url.strip()
    if not url:
        raise FetchError("INVALID_URL", "URL 为空。")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise FetchError("INVALID_URL", "URL 必须是 http/https。")

    info = _parse_github_path(url)
    if info is None:
        # Non-GitHub host: fall back to legacy single-file fetch.
        text, raw_url = await fetch_skill_markdown(url)
        return SkillBundle(text, raw_url, {})

    marker = info["marker"]
    parts: list[str] = info["path_parts"]
    last = parts[-1] if parts else ""

    if marker in {"blob", "raw"} and last.lower().endswith(".md") and last != "SKILL.md":
        # A specific non-SKILL markdown file — treat as single-file install.
        text, raw_url = await fetch_skill_markdown(url)
        return SkillBundle(text, raw_url, {})

    if marker in {"blob", "raw"} and last == "SKILL.md":
        dir_parts = parts[:-1]
    else:
        dir_parts = parts

    dir_path = "/".join(dir_parts)
    files = await _fetch_github_dir(info["owner"], info["repo"], info["branch"], dir_path)

    if "SKILL.md" not in files:
        fallback = f"{info['owner']}/{info['repo']}"
        raise FetchError(
            "NOT_FOUND",
            f"目录中未找到 SKILL.md：{dir_path or fallback}",
        )

    skill_bytes = files.pop("SKILL.md")
    try:
        text = skill_bytes.decode("utf-8")
    except UnicodeDecodeError as e:
        raise FetchError("INVALID_ENCODING", "SKILL.md 不是有效 UTF-8。") from e
    if not _looks_like_skill_md(text):
        raise FetchError(
            "INVALID_FORMAT",
            "SKILL.md 缺少 YAML frontmatter（--- ... ---）起始。",
        )

    canonical_url = (
        f"https://github.com/{info['owner']}/{info['repo']}/tree/{info['branch']}"
    )
    if dir_path:
        canonical_url = f"{canonical_url}/{dir_path}"

    return SkillBundle(text, canonical_url, files)


async def _fetch_github_dir(
    owner: str, repo: str, branch: str, path: str
) -> dict[str, bytes]:
    """Walk a GitHub repo directory and collect all files (rel path → bytes)."""
    result: dict[str, bytes] = {}
    total_bytes = 0
    file_count = 0

    async with httpx.AsyncClient(timeout=FETCH_TIMEOUT_S, follow_redirects=True) as client:
        # (repo_path, depth). BFS/DFS both fine; we use DFS via list.pop.
        stack: list[tuple[str, int]] = [(path, 0)]
        while stack:
            cur_path, depth = stack.pop()
            if depth > MAX_DEPTH:
                raise FetchError("TOO_DEEP", f"目录嵌套超过 {MAX_DEPTH} 层：{cur_path}")

            api_url = f"{GITHUB_API}/repos/{owner}/{repo}/contents/{cur_path}?ref={branch}"
            try:
                resp = await client.get(
                    api_url,
                    headers={
                        "User-Agent": _UA,
                        "Accept": "application/vnd.github+json",
                    },
                )
            except httpx.TimeoutException as e:
                raise FetchError("TIMEOUT", f"GitHub API 超时：{api_url}") from e
            except httpx.HTTPError as e:
                raise FetchError("FETCH_ERROR", f"GitHub API 请求失败：{e}") from e

            if resp.status_code == 404:
                raise FetchError("NOT_FOUND", f"GitHub 路径不存在：{cur_path or '/'}")
            if resp.status_code == 403:
                raise FetchError(
                    "FETCH_ERROR",
                    "GitHub API 拒绝访问（可能超出未认证速率限制 60/小时）。",
                )
            if resp.status_code >= 400:
                raise FetchError(
                    "FETCH_ERROR",
                    f"GitHub API HTTP {resp.status_code}：{api_url}",
                )

            data = resp.json()
            if isinstance(data, dict):
                data = [data]

            for item in data:
                name = item.get("name", "")
                if not name or name.startswith("."):
                    continue  # skip .git, .DS_Store, dotfiles
                itype = item.get("type")
                repo_rel: str = item.get("path", "")
                if path:
                    if repo_rel == path:
                        rel_to_top = ""
                    elif repo_rel.startswith(path + "/"):
                        rel_to_top = repo_rel[len(path) + 1 :]
                    else:
                        continue
                else:
                    rel_to_top = repo_rel

                if itype == "file":
                    file_count += 1
                    if file_count > MAX_FILES:
                        raise FetchError(
                            "TOO_MANY_FILES",
                            f"skill 目录文件数超过 {MAX_FILES} 上限。",
                        )
                    size = int(item.get("size", 0) or 0)
                    if size > MAX_FILE_BYTES:
                        raise FetchError(
                            "TOO_LARGE",
                            f"单文件超过 {MAX_FILE_BYTES} 字节：{rel_to_top}",
                        )
                    download_url = item.get("download_url")
                    if not download_url:
                        continue
                    try:
                        fresp = await client.get(
                            download_url, headers={"User-Agent": _UA}
                        )
                    except httpx.HTTPError as e:
                        raise FetchError(
                            "FETCH_ERROR",
                            f"下载 {rel_to_top} 失败：{e}",
                        ) from e
                    if fresp.status_code != 200:
                        raise FetchError(
                            "FETCH_ERROR",
                            f"下载 {rel_to_top} 失败：HTTP {fresp.status_code}",
                        )
                    body = fresp.content
                    if len(body) > MAX_FILE_BYTES:
                        raise FetchError(
                            "TOO_LARGE",
                            f"单文件超过 {MAX_FILE_BYTES} 字节：{rel_to_top}",
                        )
                    total_bytes += len(body)
                    if total_bytes > MAX_BUNDLE_BYTES:
                        raise FetchError(
                            "TOO_LARGE",
                            f"skill 目录总大小超过 {MAX_BUNDLE_BYTES} 字节上限。",
                        )
                    result[rel_to_top] = body
                elif itype == "dir":
                    stack.append((repo_rel, depth + 1))
                # 忽略 symlink / submodule
    return result


# ---------------------------------------------------------------------------
# Legacy single-file entry (kept for backward compat + non-GitHub URLs).
# ---------------------------------------------------------------------------

def resolve_skill_url(url: str) -> str:
    """Given a URL, return the raw URL of the SKILL.md file."""
    url = url.strip()
    if not url:
        raise FetchError("INVALID_URL", "URL 为空。")
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise FetchError("INVALID_URL", "URL 必须是 http/https。")

    host = parsed.netloc.lower()
    if host in RAW_HOSTS:
        if not url.lower().endswith(".md"):
            return url.rstrip("/") + "/SKILL.md"
        return url

    if host in GITHUB_HOSTS:
        return _github_to_raw(parsed.path)

    if not url.lower().endswith(".md"):
        return url.rstrip("/") + "/SKILL.md"
    return url


def _github_to_raw(path: str) -> str:
    parts = [p for p in path.split("/") if p]
    if len(parts) < 2:
        raise FetchError("INVALID_URL", "GitHub URL 必须包含 owner/repo。")
    owner, repo = parts[0], parts[1]
    if len(parts) == 2:
        raise FetchError(
            "INVALID_URL",
            "请传入 SKILL.md 的完整路径，如 https://github.com/owner/repo/tree/main/my-skill。",
        )
    marker = parts[2]
    if marker not in {"blob", "tree", "raw"}:
        raise FetchError("INVALID_URL", "不支持的 GitHub 路径类型（应包含 blob/tree/raw）。")
    if len(parts) < 4:
        raise FetchError("INVALID_URL", "GitHub URL 缺少分支/路径信息。")
    branch = parts[3]
    remainder = parts[4:]
    if not remainder:
        raise FetchError("INVALID_URL", "GitHub URL 缺少文件路径。")

    tail = "/".join(remainder)
    if not tail.lower().endswith(".md"):
        tail = tail.rstrip("/") + "/SKILL.md"
    return f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{tail}"


async def fetch_skill_markdown(url: str) -> tuple[str, str]:
    """Download a single SKILL.md file. Returns (text, canonical_raw_url)."""
    raw_url = resolve_skill_url(url)
    try:
        async with httpx.AsyncClient(timeout=FETCH_TIMEOUT_S, follow_redirects=True) as client:
            resp = await client.get(raw_url, headers={"User-Agent": _UA})
    except httpx.TimeoutException as e:
        raise FetchError("TIMEOUT", f"下载超时（>{FETCH_TIMEOUT_S:.0f}s）：{raw_url}") from e
    except httpx.HTTPError as e:
        raise FetchError("FETCH_ERROR", f"下载失败：{e}") from e

    if resp.status_code == 404:
        raise FetchError("NOT_FOUND", f"未找到 SKILL.md：{raw_url}")
    if resp.status_code >= 400:
        raise FetchError(
            "FETCH_ERROR",
            f"下载失败（HTTP {resp.status_code}）：{raw_url}",
        )

    content = resp.content
    if len(content) > MAX_FILE_BYTES:
        raise FetchError("TOO_LARGE", f"SKILL.md 超过 {MAX_FILE_BYTES} 字节上限。")

    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError as e:
        raise FetchError("INVALID_ENCODING", "SKILL.md 不是有效 UTF-8。") from e

    if not _looks_like_skill_md(text):
        raise FetchError(
            "INVALID_FORMAT",
            "下载内容不像是 SKILL.md（缺少 frontmatter 起始 ---）。",
        )
    return text, raw_url


def _looks_like_skill_md(text: str) -> bool:
    return bool(re.match(r"^---\s*\n", text))
