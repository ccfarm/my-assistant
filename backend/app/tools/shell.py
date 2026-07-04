"""Shell command execution tool (bash)."""

from __future__ import annotations

import asyncio
import logging
import os

from langchain_core.tools import tool

logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT_S = 30.0
_MAX_TIMEOUT_S = 120.0
_MAX_OUTPUT_BYTES = 32 * 1024


@tool("bash", parse_docstring=True)
async def bash(
    command: str,
    cwd: str | None = None,
    timeout: float = _DEFAULT_TIMEOUT_S,
) -> str:
    """Run a shell command via /bin/bash -lc and return exit code, stdout, and stderr.

    Use for local file inspection (ls, cat, grep, wc), git status, running local
    scripts, or any quick shell workflow. Output is truncated to ~32KB per stream.
    Commands run on the same user account as the assistant process. Prefer safe,
    read-only commands unless the user has clearly asked for a mutating action.

    Args:
        command: The shell command to run. Piping, redirects, and env vars are OK.
        cwd: Optional working directory. Defaults to the backend process cwd.
        timeout: Seconds before the command is killed. Default 30, max 120.
    """
    if not command.strip():
        return "bash 失败：command 为空。"
    if timeout <= 0:
        return "bash 失败：timeout 必须为正数。"
    timeout = min(float(timeout), _MAX_TIMEOUT_S)

    if cwd:
        if not os.path.isdir(cwd):
            return f"bash 失败：cwd 不存在或不是目录：{cwd}"
    resolved_cwd = cwd or os.getcwd()

    try:
        proc = await asyncio.create_subprocess_exec(
            "/bin/bash",
            "-lc",
            command,
            cwd=resolved_cwd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError:
        return "bash 失败：/bin/bash 不可用。"
    except OSError as e:
        return f"bash 失败：无法启动进程 — {e}"

    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        timed_out = False
    except asyncio.TimeoutError:
        proc.kill()
        try:
            stdout, stderr = await proc.communicate()
        except Exception:  # noqa: BLE001
            stdout, stderr = b"", b""
        timed_out = True

    def _decode(data: bytes) -> tuple[str, bool]:
        truncated = len(data) > _MAX_OUTPUT_BYTES
        head = data[:_MAX_OUTPUT_BYTES]
        return head.decode("utf-8", errors="replace"), truncated

    out_text, out_trunc = _decode(stdout)
    err_text, err_trunc = _decode(stderr)

    parts = [
        f"exit code: {proc.returncode if not timed_out else 'killed (timeout)'}",
        f"cwd: {resolved_cwd}",
    ]
    if timed_out:
        parts.append(f"[timeout after {int(timeout)}s]")
    parts.append("--- stdout ---")
    parts.append(out_text.rstrip() or "(empty)")
    if out_trunc:
        parts.append("[stdout truncated]")
    parts.append("--- stderr ---")
    parts.append(err_text.rstrip() or "(empty)")
    if err_trunc:
        parts.append("[stderr truncated]")
    return "\n".join(parts)
