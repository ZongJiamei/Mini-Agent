import json
import re
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[2] / "prompts" / "runtime"


def load_prompt(root: Path = DEFAULT) -> tuple[str, str]:
    try:
        config = json.loads((root / "active.json").read_text(encoding="utf-8"))
        version = config["version"]
        if config["scene"] != "runtime" or not re.fullmatch(r"v[1-9][0-9]*", version):
            raise ValueError
        content = (root / f"{version}.md").read_text(encoding="utf-8").strip()
        if not content:
            raise ValueError
        return version, content
    except (KeyError, ValueError, TypeError, OSError):
        raise ValueError("运行时模板无效或不存在") from None
