"""HTTP tools: a curl-like request tool and a readable page fetcher."""

from __future__ import annotations

import logging
import re

import httpx
from langchain_core.tools import tool

logger = logging.getLogger(__name__)

_TIMEOUT_S = 15.0
_MAX_BYTES = 200 * 1024
_UA = "my-assistant/http-tool"
_ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"}


@tool("http_request", parse_docstring=True)
async def http_request(
    url: str,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: str | None = None,
) -> str:
    """Make an HTTP request (like curl) and return status, headers, and body.

    Use for calling public APIs, triggering webhooks, or inspecting an endpoint.
    The response body is truncated to ~200KB. Do not send secrets you were not given.

    Args:
        url: The full http/https URL to request.
        method: HTTP method (GET, POST, PUT, PATCH, DELETE, HEAD). Defaults to GET.
        headers: Optional request headers as a JSON object.
        body: Optional raw request body string (e.g. a JSON payload for POST).
    """
    method = method.upper().strip()
    if method not in _ALLOWED_METHODS:
        return f"http_request 失败：不支持的方法 {method}。"
    if not url.lower().startswith(("http://", "https://")):
        return "http_request 失败：URL 必须以 http:// 或 https:// 开头。"

    req_headers = {"User-Agent": _UA, **(headers or {})}
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT_S, follow_redirects=True) as client:
            resp = await client.request(
                method, url, headers=req_headers, content=body
            )
    except httpx.TimeoutException:
        return f"http_request 超时（>{int(_TIMEOUT_S)}s）：{url}"
    except httpx.HTTPError as e:
        return f"http_request 失败：{e}"

    raw = resp.content[:_MAX_BYTES]
    try:
        text = raw.decode(resp.encoding or "utf-8", errors="replace")
    except (LookupError, UnicodeDecodeError):
        text = raw.decode("utf-8", errors="replace")
    truncated = len(resp.content) > _MAX_BYTES

    header_lines = "\n".join(f"{k}: {v}" for k, v in resp.headers.items())
    body_note = "\n\n[body truncated]" if truncated else ""
    return (
        f"HTTP {resp.status_code} {resp.reason_phrase}\n"
        f"--- headers ---\n{header_lines}\n"
        f"--- body ---\n{text}{body_note}"
    )


_SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b[^>]*>.*?</\1>", re.DOTALL | re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\n\s*\n\s*\n+")


@tool("fetch_url_as_text", parse_docstring=True)
async def fetch_url_as_text(url: str) -> str:
    """Fetch a web page and return its main text content (HTML tags stripped).

    Use this when the user gives you a specific link and asks you to read,
    summarize, or extract information from that page. Unlike web_search, this
    returns the actual page content rather than search snippets.

    Args:
        url: The full http/https URL of the page to read.
    """
    if not url.lower().startswith(("http://", "https://")):
        return "fetch_url_as_text 失败：URL 必须以 http:// 或 https:// 开头。"

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT_S, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": _UA})
    except httpx.TimeoutException:
        return f"fetch_url_as_text 超时（>{int(_TIMEOUT_S)}s）：{url}"
    except httpx.HTTPError as e:
        return f"fetch_url_as_text 失败：{e}"

    if resp.status_code >= 400:
        return f"fetch_url_as_text 失败：HTTP {resp.status_code} — {url}"

    raw = resp.content[:_MAX_BYTES]
    content_type = resp.headers.get("content-type", "")
    text = raw.decode(resp.encoding or "utf-8", errors="replace")

    if "html" in content_type or "<html" in text[:2000].lower():
        text = _html_to_text(text)

    text = text.strip()
    if not text:
        return "fetch_url_as_text：页面为空或无法提取正文。"
    if len(resp.content) > _MAX_BYTES:
        text += "\n\n[content truncated]"
    return text


def _html_to_text(html: str) -> str:
    html = _SCRIPT_STYLE_RE.sub(" ", html)
    html = _TAG_RE.sub(" ", html)
    html = _unescape(html)
    html = re.sub(r"[ \t]+", " ", html)
    html = _WS_RE.sub("\n\n", html)
    return html


def _unescape(text: str) -> str:
    import html as html_mod

    return html_mod.unescape(text)
