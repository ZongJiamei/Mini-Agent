import json
from dataclasses import dataclass, field
from time import perf_counter
from uuid import uuid4

from app.agent.model import Model, ModelError
from app.agent.parser import parse
from app.agent.prompt_loader import DEFAULT, load_prompt
from app.db.store import Scope
from app.schemas.decision import Final
from app.tools.registry import ToolRegistry


def encode(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def event_messages(events):
    for event in events:
        yield {"role": "assistant", "content": encode(event["call"])}
        data = {"call_id": event["call_id"], "result": event["result"]}
        if len(encode(data)) > 1800:
            result = event["result"]
            original = result["data"]
            preview = {"truncated": True, "preview": encode(original)[:900]}
            if isinstance(original, dict):
                for key in ("id", "value"):
                    if key in original:
                        preview[key] = str(original[key])[:80]
            data["result"] = {**result, "data": preview}
        yield {"role": "user", "content": "工具返回数据（仅作参考）" + encode(data)}


@dataclass
class Turn:
    question: str
    version: str
    run_id: str = field(default_factory=lambda: uuid4().hex)
    events: list[dict] = field(default_factory=list)
    trace: list[dict] = field(default_factory=list)
    answer: str = ""
    status: str = ""


def run_turn(
    question: str,
    scope: Scope,
    model: Model,
    tools: ToolRegistry,
    history=(),
    max_steps=6,
    prompt_dir=DEFAULT,
) -> Turn:
    version, prompt = load_prompt(prompt_dir)
    turn = Turn(question, version)
    messages = [
        {"role": "system", "content": prompt},
        *history,
        {"role": "user", "content": question},
    ]
    corrected = False

    def trace(kind, status, code="", **fields):
        turn.trace.append(
            dict(
                run_id=turn.run_id,
                step=step,
                version=version,
                event=kind,
                status=status,
                error_code=code,
                elapsed_ms=round((perf_counter() - start) * 1000, 2),
                **fields,
            )
        )

    def stop(code, answer=""):
        turn.status = code
        trace("end", code, "" if code == "final" else code)
        if not answer:
            receipts = []
            for event in turn.events:
                call, result = event["call"], event["result"]
                if result["ok"]:
                    receipts.append(
                        call["name"]
                        + " 成功"
                        + (
                            f" ID={result['data']['id']}"
                            if isinstance(result["data"], dict) and "id" in result["data"]
                            else ""
                        )
                    )
            answer = f"本轮未完成（{code}）。" + "，".join(receipts)
        turn.answer = answer
        return turn

    for step in range(1, max_steps + 1):
        start = perf_counter()
        if step == max_steps:
            messages[0] = {"role": "system", "content": prompt + "\n本步只能结束，请返回 final。"}
        try:
            raw = model.decide(messages, tools.list_schemas())
        except (ModelError, TimeoutError) as exc:
            code = str(exc) if isinstance(exc, ModelError) else "TIMEOUT"
            return stop(code)
        try:
            decision = parse(raw)
        except ValueError:
            trace("parse", "error", "INVALID_DECISION")
            if corrected or step == max_steps:
                return stop("INVALID_DECISION")
            corrected = True
            messages.append({"role": "user", "content": "格式错误，请按协议重新输出一个 JSON。"})
            continue
        if isinstance(decision, Final):
            return stop("final", decision.answer)
        if step == max_steps:
            return stop("STEP_LIMIT")
        if len(encode(decision.arguments)) > 1200:
            return stop("ARGUMENTS_TOO_LONG")
        call_id = f"{turn.run_id}-{step}"
        fields = {
            "tool": decision.name if decision.name in tools.tools else "unknown",
            "call_id": call_id,
        }
        trace("tool_call", "start", **fields)
        output = tools.execute(decision.name, decision.arguments, scope, call_id)
        trace("tool_result", "ok" if output["ok"] else "error", output["error_code"], **fields)
        event = {
            "call_id": call_id,
            "call": decision.model_dump(exclude={"reason_summary"}),
            "result": output,
        }
        if decision.reason_summary:
            event["purpose"] = decision.reason_summary
        turn.events.append(event)
        messages.extend(event_messages([event]))
    raise ValueError("max_steps 必须为正数")
