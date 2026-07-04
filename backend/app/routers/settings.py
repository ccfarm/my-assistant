"""Settings status + test endpoints."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter
from pydantic import BaseModel

from app.config import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/settings", tags=["settings"])

TEST_TIMEOUT_S = 5.0


class SettingsStatus(BaseModel):
    deepseek: str
    tavily: str
    deepseek_model: str
    data_dir: str


class TestResult(BaseModel):
    ok: bool
    message: str


class TestResponse(BaseModel):
    deepseek: TestResult
    tavily: TestResult


@router.get("", response_model=SettingsStatus)
async def get_status() -> SettingsStatus:
    s = get_settings()
    return SettingsStatus(
        deepseek="configured" if s.deepseek_api_key else "missing",
        tavily="configured" if s.tavily_api_key else "missing",
        deepseek_model=s.deepseek_model,
        data_dir=str(s.data_dir),
    )


async def _test_deepseek() -> TestResult:
    s = get_settings()
    if not s.deepseek_api_key:
        return TestResult(ok=False, message="DEEPSEEK_API_KEY 未配置")
    try:
        from langchain_openai import ChatOpenAI

        llm = ChatOpenAI(
            base_url=s.deepseek_base_url,
            model=s.deepseek_model,
            api_key=s.deepseek_api_key,
            timeout=TEST_TIMEOUT_S,
            max_retries=0,
        )
        resp = await asyncio.wait_for(llm.ainvoke("ping"), timeout=TEST_TIMEOUT_S)
        text = getattr(resp, "content", "")
        if isinstance(text, list):
            text = "".join(
                p.get("text", "") if isinstance(p, dict) else str(p) for p in text
            )
        return TestResult(ok=True, message=f"DeepSeek OK · {str(text)[:50] or 'empty response'}")
    except asyncio.TimeoutError:
        return TestResult(ok=False, message="DeepSeek 请求超时 (5s)")
    except Exception as e:  # noqa: BLE001
        return TestResult(ok=False, message=f"DeepSeek 错误: {type(e).__name__}: {e}")


async def _test_tavily() -> TestResult:
    s = get_settings()
    if not s.tavily_api_key:
        return TestResult(ok=False, message="TAVILY_API_KEY 未配置")
    try:
        from langchain_tavily import TavilySearch

        tool = TavilySearch(max_results=1, tavily_api_key=s.tavily_api_key)
        result = await asyncio.wait_for(
            tool.ainvoke({"query": "hello"}), timeout=TEST_TIMEOUT_S
        )
        count = len(result.get("results", [])) if isinstance(result, dict) else 0
        return TestResult(ok=True, message=f"Tavily OK · 返回 {count} 条结果")
    except asyncio.TimeoutError:
        return TestResult(ok=False, message="Tavily 请求超时 (5s)")
    except Exception as e:  # noqa: BLE001
        return TestResult(ok=False, message=f"Tavily 错误: {type(e).__name__}: {e}")


@router.post("/test", response_model=TestResponse)
async def test_settings() -> TestResponse:
    deepseek, tavily = await asyncio.gather(_test_deepseek(), _test_tavily())
    return TestResponse(deepseek=deepseek, tavily=tavily)
