import os
from dataclasses import dataclass, field
from pathlib import Path

LOCAL_ENV = Path(__file__).resolve().parents[2] / ".env.local"
MODEL_KEYS = ("MODEL_NAME", "MODEL_BASE_URL", "MODEL_API_KEY")


def local_config(path: Path) -> dict[str, str]:
    """只读项目根目录的简单 KEY=value 配置，不执行变量展开。"""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeError):
        raise ValueError("无法读取本地模型配置") from None
    values = {}
    for line in lines:
        key, sep, value = line.partition("=")
        key = key.strip()
        if not key or key.startswith("#"):
            continue
        if not sep or key not in (*MODEL_KEYS, "MAX_STEPS") or key in values:
            raise ValueError("本地配置包含重复或不支持的字段")
        values[key] = value.strip()
    return values


@dataclass(frozen=True)
class Settings:
    max_steps: int
    name: str
    base_url: str
    key: str = field(repr=False)

    @classmethod
    def load(cls, mode: str, *, local_path: Path | None = None):
        # 三个模型字段来自同一来源，避免把本地密钥发送到环境变量指定的其他地址。
        live = mode == "live"
        use_env = any(k in os.environ for k in MODEL_KEYS)
        local = local_config(local_path) if live and local_path and not use_env else {}
        try:
            steps = int(os.getenv("MAX_STEPS", local.get("MAX_STEPS", "6")))
            if not 1 <= steps <= 50:
                raise ValueError
        except ValueError:
            raise ValueError("MAX_STEPS 必须是 1 到 50 的整数") from None
        source = os.environ if use_env else local
        values = {k: source.get(k, "").strip() if live else "" for k in MODEL_KEYS}
        missing = [k for k, v in values.items() if not v]
        if live and missing:
            raise ValueError("缺少环境变量 " + ", ".join(missing))
        return cls(steps, *values.values())
