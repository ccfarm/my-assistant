"""Tavily search tool."""

from __future__ import annotations

import logging
from typing import Any

from langchain_core.tools import tool

from app.config import get_settings

logger = logging.getLogger(__name__)


@tool("web_search", parse_docstring=True)
async def web_search(query: str) -> str:
    """Search the public web via Tavily and return a compact summary.

    Args:
        query: The search query. Use natural language, be specific.
    """
    settings = get_settings()
    if not settings.tavily_api_key:
        return "web_search 不可用：TAVILY_API_KEY 未配置。请让用户在 backend/.env 中设置后重启。"

    try:
        from langchain_tavily import TavilySearch
    except ImportError:
        return "web_search 不可用：缺少 langchain-tavily 依赖。"

    try:
        tool_impl = TavilySearch(max_results=5, tavily_api_key=settings.tavily_api_key)
        raw: Any = await tool_impl.ainvoke({"query": query})
    except Exception as e:  # noqa: BLE001
        logger.exception("tavily search failed")
        return f"web_search 失败：{e}"

    return _format_results(raw)


def _format_results(raw: Any) -> str:
    if isinstance(raw, str):
        return raw
    results = raw.get("results") if isinstance(raw, dict) else None
    if not results:
        return "未找到相关结果。"
    lines: list[str] = []
    answer = raw.get("answer") if isinstance(raw, dict) else None
    if answer:
        lines.append(f"摘要: {answer}\n")
    for i, item in enumerate(results, 1):
        title = item.get("title", "").strip()
        url = item.get("url", "").strip()
        content = item.get("content", "").strip().replace("\n", " ")
        if len(content) > 400:
            content = content[:400] + "..."
        lines.append(f"[{i}] {title}\n    {url}\n    {content}")
    return "\n".join(lines)
