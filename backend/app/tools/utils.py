"""Small utility tools: current time and safe expression calculator."""

from __future__ import annotations

import ast
import operator
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from langchain_core.tools import tool


@tool("get_current_time", parse_docstring=True)
def get_current_time(timezone_name: str = "UTC") -> str:
    """Return the current date and time.

    Use this when the user asks about "today", "now", the current date, or when
    an answer depends on knowing the wall-clock time. Defaults to UTC; pass an
    IANA timezone name (e.g. "Asia/Shanghai", "America/New_York") for local time.

    Args:
        timezone_name: IANA timezone name. Defaults to "UTC".
    """
    tz: timezone | ZoneInfo
    if timezone_name.upper() == "UTC":
        tz = timezone.utc
        tz_label = "UTC"
    else:
        try:
            tz = ZoneInfo(timezone_name)
            tz_label = timezone_name
        except ZoneInfoNotFoundError:
            return f"get_current_time 失败：未知时区 {timezone_name}"
    now = datetime.now(tz)
    return (
        f"{now.isoformat(timespec='seconds')} "
        f"({tz_label}, {now.strftime('%A')}, ISO date {now.date().isoformat()})"
    )


_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _eval_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError(f"不支持的常量：{node.value!r}")
    if isinstance(node, ast.BinOp):
        op = _BIN_OPS.get(type(node.op))
        if op is None:
            raise ValueError(f"不支持的运算符：{type(node.op).__name__}")
        return op(_eval_node(node.left), _eval_node(node.right))
    if isinstance(node, ast.UnaryOp):
        op = _UNARY_OPS.get(type(node.op))
        if op is None:
            raise ValueError(f"不支持的一元运算符：{type(node.op).__name__}")
        return op(_eval_node(node.operand))
    raise ValueError(f"不支持的表达式节点：{type(node).__name__}")


@tool("calc", parse_docstring=True)
def calc(expression: str) -> str:
    """Evaluate a numeric expression safely (no variables, no function calls).

    Use for arithmetic, unit conversions, quick statistics, or any calculation
    where you want a reliable answer instead of doing math in your head.
    Supported operators: + - * / // % **, and parentheses.

    Args:
        expression: A pure numeric expression, e.g. "(1+2)*3" or "2**10 / 7".
    """
    try:
        tree = ast.parse(expression, mode="eval")
        result = _eval_node(tree)
    except (SyntaxError, ValueError, ZeroDivisionError, TypeError) as e:
        return f"calc 失败：{e}"
    if isinstance(result, float) and result.is_integer():
        result = int(result)
    return str(result)
