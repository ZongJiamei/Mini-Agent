import json

from app.schemas.decision import Call, Final, adapter


def unique_keys(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError
    return dict(pairs)


def parse(raw: str) -> Call | Final:
    try:
        data = json.loads(raw, object_pairs_hook=unique_keys)
        # 拒绝非有限数、浮点溢出和无法写入 UTF-8 数据库的字符串。
        json.dumps(data, ensure_ascii=False, allow_nan=False).encode("utf-8")
        return adapter.validate_python(data)
    except (TypeError, ValueError, RecursionError):
        raise ValueError("INVALID_DECISION") from None
