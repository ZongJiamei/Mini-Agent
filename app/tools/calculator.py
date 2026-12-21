import ast
import operator
import re
from decimal import Decimal, DecimalException

from pydantic import Field

from app.tools.registry import Args, ToolError


class Expression(Args):
    expression: str = Field(min_length=1, max_length=128)


OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def calculate(args, scope, call_id):
    source = args.expression
    if not re.fullmatch(r"[0-9.+*/() -]+", source):
        raise ToolError("仅支持十进制四则运算和括号")

    def visit(node, depth=0):
        if depth > 16:
            raise ToolError("表达式层级过深")
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = Decimal(ast.get_source_segment(source, node))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand, depth + 1) * (-1 if isinstance(node.op, ast.USub) else 1)
        elif isinstance(node, ast.BinOp) and type(node.op) in OPS:
            value = OPS[type(node.op)](visit(node.left, depth + 1), visit(node.right, depth + 1))
        else:
            raise ToolError("不支持此运算")
        if not value.is_finite() or abs(value) > 10**18:
            raise ToolError("超出数值范围")
        return value

    try:
        return {"value": str(visit(ast.parse(source, mode="eval").body))}
    except (SyntaxError, DecimalException):
        raise ToolError("表达式错误或除数为零") from None
