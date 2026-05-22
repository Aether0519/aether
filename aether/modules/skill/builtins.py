"""内置 Skill 函数"""

from __future__ import annotations

import json
import math


def calc_expression(expression: str) -> str:
    """安全计算数学表达式"""
    # 允许的数学函数
    allowed = {
        "abs": abs, "round": round, "min": min, "max": max,
        "sqrt": math.sqrt, "pow": pow, "log": math.log, "log10": math.log10,
        "sin": math.sin, "cos": math.cos, "tan": math.tan,
        "pi": math.pi, "e": math.e,
        "ceil": math.ceil, "floor": math.floor,
    }

    # 安全检查：只允许数字、运算符、允许的函数名
    import re
    cleaned = expression
    for name in allowed:
        cleaned = cleaned.replace(name, "")
    if re.search(r"[a-zA-Z_]", cleaned):
        return f"错误: 不支持的函数或变量"

    try:
        result = eval(expression, {"__builtins__": {}}, allowed)
        return str(result)
    except Exception as e:
        return f"计算错误: {e}"


def format_json(json_str: str) -> str:
    """格式化 JSON 字符串"""
    try:
        data = json.loads(json_str)
        return json.dumps(data, indent=2, ensure_ascii=False)
    except json.JSONDecodeError as e:
        return f"JSON 解析错误: {e}"


def validate_json(json_str: str) -> str:
    """验证 JSON 字符串是否有效"""
    try:
        json.loads(json_str)
        return "JSON 格式有效"
    except json.JSONDecodeError as e:
        return f"JSON 格式无效: {e}"
