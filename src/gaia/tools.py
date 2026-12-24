"""Explicitly allowlisted, schema-validated tools available to the agent."""
from __future__ import annotations
import ast
import json
import math
import operator
from datetime import datetime, timezone
from typing import Any, Callable

class ToolError(ValueError):
    """A tool invocation was invalid or could not be completed safely."""

_ALLOWED_BINOPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_ALLOWED_UNARY: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos, ast.USub: operator.neg,
}

def safe_calculate(expression: str) -> int | float:
    if not isinstance(expression, str) or not expression.strip() or len(expression) > 160:
        raise ToolError("Expression must contain 1 to 160 characters")
    try:
        root = ast.parse(expression.replace("^", "**"), mode="eval")
    except SyntaxError as exc:
        raise ToolError("Expression is not valid arithmetic") from exc
    nodes = list(ast.walk(root))
    if len(nodes) > 40:
        raise ToolError("Expression is too complex")

    def evaluate(node: ast.AST) -> int | float:
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in {int, float}:
            value = node.value
            if abs(value) > 1e100:
                raise ToolError("Number is outside the supported range")
            return value
        if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_UNARY:
            return _ALLOWED_UNARY[type(node.op)](evaluate(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and (abs(right) > 12 or abs(left) > 1e12):
                raise ToolError("Exponentiation is limited to safe values")
            try:
                result = _ALLOWED_BINOPS[type(node.op)](left, right)
            except (ArithmeticError, OverflowError) as exc:
                raise ToolError("Arithmetic operation cannot be completed") from exc
            if isinstance(result, complex) or not isinstance(result, (int, float)):
                raise ToolError("Result must be a real number")
            try:
                finite = math.isfinite(float(result))
            except (TypeError, OverflowError):
                finite = False
            if not finite or abs(result) > 1e100:
                raise ToolError("Result is outside the supported range")
            return result
        raise ToolError("Only numeric constants and basic arithmetic operators are allowed")

    result = evaluate(root)
    return int(result) if isinstance(result, float) and result.is_integer() else result

class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, tuple[dict[str, Any], Callable[[dict[str, Any]], Any]]] = {
            "calculator": (
                {"type": "function", "function": {
                    "name": "calculator", "description": "Evaluate a simple arithmetic expression safely.",
                    "parameters": {"type": "object", "properties": {"expression": {"type": "string", "maxLength": 160}},
                                   "required": ["expression"], "additionalProperties": False},
                }},
                self._calculate,
            ),
            "get_current_time": (
                {"type": "function", "function": {
                    "name": "get_current_time", "description": "Return the current UTC date and time.",
                    "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
                }},
                self._current_time,
            ),
        }

    def definitions(self) -> list[dict[str, Any]]:
        return [spec for spec, _ in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any]) -> Any:
        if name not in self._tools:
            raise ToolError("Tool is not registered")
        if not isinstance(arguments, dict):
            raise ToolError("Tool arguments must be a JSON object")
        try:
            return self._tools[name][1](arguments)
        except ToolError:
            raise
        except Exception as exc:
            raise ToolError("Tool execution failed") from exc

    @staticmethod
    def _calculate(arguments: dict[str, Any]) -> dict[str, int | float]:
        if set(arguments) != {"expression"}:
            raise ToolError("calculator requires only an expression argument")
        return {"result": safe_calculate(arguments["expression"])}

    @staticmethod
    def _current_time(arguments: dict[str, Any]) -> dict[str, str]:
        if arguments:
            raise ToolError("get_current_time does not accept arguments")
        now = datetime.now(timezone.utc)
        return {"utc": now.isoformat(timespec="seconds"), "timezone": "UTC"}
