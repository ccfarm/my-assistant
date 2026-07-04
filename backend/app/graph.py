"""LangGraph agent definition."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.prebuilt import create_react_agent

from app.config import get_settings
from app.skills.loader import load_active_skills
from app.soul import load_soul_text
from app.tools.http import fetch_url_as_text, http_request
from app.tools.search import web_search
from app.tools.shell import bash
from app.tools.skills import install_skill_from_url
from app.tools.utils import calc, get_current_time

SYSTEM_PROMPT = """你是一个个人助理，帮助用户完成信息检索与日常问答。默认使用中文回答。

你可以使用以下工具：
- web_search(query): 通过 Tavily 搜索公开互联网信息。用于时效性/事实性问题。
- fetch_url_as_text(url): 抓取用户给出的具体网页并返回正文，用于"帮我读一下这篇/总结这个链接"。
- http_request(url, method, headers, body): 类似 curl，用于调用公开 API、触发 webhook、探测端点。
- bash(command, cwd?, timeout?): 在本地机器执行 shell 命令。默认只做只读操作（ls / cat / grep / git status 等），除非用户明确要求写入或修改。
- get_current_time(timezone_name?): 获取当前日期/时间，涉及"今天/现在/最近"或时间敏感判断时先调用。
- calc(expression): 安全的表达式计算器（+ - * / // % ** 与括号）。做算术时优先用它，避免心算出错。
- install_skill_from_url(url): 用户给你一个 SKILL.md 的 GitHub / raw URL，将其安装为一个 skill。

只在真正需要时才调用工具；能直接回答的问题不必调用。"""


def _build_skill_block(skills: list[dict[str, Any]]) -> str:
    parts = ["<available_skills>"]
    for s in skills:
        parts.append(f'<skill name="{s["name"]}">')
        parts.append(f"## 描述\n{s['description']}\n")
        parts.append(f"## 指令\n{s['prompt']}")
        parts.append("</skill>")
    parts.append("</available_skills>")
    parts.append(
        "当用户意图匹配某个 skill 时，遵循该 skill 的指令执行；否则按默认方式回复。"
    )
    return "\n".join(parts)


def _build_soul_block(soul_text: str) -> str:
    body = soul_text.strip()
    if not body:
        return ""
    return (
        "<user_soul>\n"
        "以下是用户对你的自定义指令与个人偏好，请在整段对话中始终尊重并遵循。"
        "若与 skill 指令冲突，以 skill 指令为准；若与用户当前明确请求冲突，以当前请求为准。\n\n"
        f"{body}\n"
        "</user_soul>"
    )


def _inline_skill_hook(state: dict[str, Any]) -> dict[str, Any]:
    """pre_model_hook: prepend SystemPrompt + soul + active-skill block."""
    skills = load_active_skills()
    soul_text = load_soul_text()
    messages = list(state.get("messages", []))
    non_system = [m for m in messages if not isinstance(m, SystemMessage)]

    segments = [SYSTEM_PROMPT]
    soul_block = _build_soul_block(soul_text)
    if soul_block:
        segments.append(soul_block)
    if skills:
        segments.append(_build_skill_block(skills))

    head = SystemMessage(content="\n\n".join(segments))
    return {"llm_input_messages": [head, *non_system]}


def _select_pre_model_hook():
    mode = os.getenv("SKILL_HOOK_MODE", "inline").lower()
    if mode == "inline":
        return _inline_skill_hook
    # Future: mode == "lookup" would go here.
    return _inline_skill_hook


@lru_cache
def _llm() -> ChatOpenAI:
    settings = get_settings()
    return ChatOpenAI(
        api_key=settings.deepseek_api_key or "sk-placeholder",
        base_url=settings.deepseek_base_url,
        model=settings.deepseek_model,
        temperature=0.7,
        streaming=True,
    )


def get_llm() -> ChatOpenAI:
    return _llm()


_checkpointer_cm = None
_checkpointer = None


async def get_checkpointer() -> AsyncSqliteSaver:
    global _checkpointer_cm, _checkpointer
    if _checkpointer is None:
        settings = get_settings()
        _checkpointer_cm = AsyncSqliteSaver.from_conn_string(str(settings.db_path))
        _checkpointer = await _checkpointer_cm.__aenter__()
    return _checkpointer


async def get_graph():
    checkpointer = await get_checkpointer()
    return create_react_agent(
        _llm(),
        tools=[
            web_search,
            fetch_url_as_text,
            http_request,
            bash,
            get_current_time,
            calc,
            install_skill_from_url,
        ],
        checkpointer=checkpointer,
        pre_model_hook=_select_pre_model_hook(),
    )
