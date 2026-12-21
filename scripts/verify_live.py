"""显式运行 python -m scripts.verify_live。会发起真实计费请求。"""

import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from app.agent.live import Live
from app.core.settings import LOCAL_ENV, Settings
from app.db.store import connect
from app.services.session_service import SessionService


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify(settings, client, path):
    model = Live(settings, client)
    requests = 0
    turns = 0

    def ask(window, prompt):
        nonlocal requests, turns
        # 每条输入重新建连接，确保恢复依赖持久化状态。
        with closing(connect(path)) as db:
            session = SessionService(db, ("acceptance", window))
            turn = session.chat(prompt, model, settings.max_steps)
        turns += 1
        requests += turn.trace[-1]["step"]
        actions = [e["call"]["name"] for e in turn.events]
        print(
            f"{turns:02} {window} {turn.version} steps={turn.trace[-1]['step']} "
            f"tools={','.join(actions) or '-'} status={turn.status}",
            flush=True,
        )
        check(turn.status == "final", "未正常结束")
        check(all(e["result"]["ok"] for e in turn.events), "存在失败的工具事件")
        check(settings.key not in str(turn.trace) + turn.answer, "脱敏检查失败")
        return turn, actions

    def items(window):
        with closing(connect(path)) as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT text, done FROM todos WHERE user=? AND session=? ORDER BY id",
                    ("acceptance", window),
                )
            ]

    def check_weather(turn, day):
        args = [e["call"]["arguments"] for e in turn.events if e["call"]["name"] == "weather"]
        check({"city": "杭州", "day": day} in args, "城市或日期不符")
        data = next(e["result"]["data"] for e in turn.events if e["call"]["name"] == "weather")
        check(
            data["provider"] == "Open-Meteo" and data["date"] and data["low_c"] <= data["high_c"],
            "没有取得真实天气预报",
        )
        check("杭州" in turn.answer and "模拟" not in turn.answer, "天气答复异常")

    direct, actions = ask("direct", "你好，请只回复“准备好了”。")
    check(not actions and "准备好了" in direct.answer, "直接回复异常")

    weather, actions = ask("w1", "查一下杭州明天的天气，再把「出门带伞」记到待办。")
    check(actions[:2] == ["weather", "todo"], "天气与待办的执行顺序不符")
    check_weather(weather, "明天")
    check(items("w1") == [{"text": "出门带伞", "done": 0}], "天气待办异常")

    report, actions = ask(
        "w2", "本周完成了登录和单测，帮我写两句周报，再把「周五发周报」记到待办。"
    )
    check("todo" in actions and "登录" in report.answer and "测" in report.answer, "周报异常")
    check(items("w2") == [{"text": "周五发周报", "done": 0}], "周报待办异常")

    city, actions = ask("w1", "刚才查的是哪座城市？")
    check(not actions and "杭州" in city.answer, "城市追问异常")
    short, actions = ask("w2", "把刚才的周报改成一句话。")
    check(
        not actions
        and "登录" in short.answer
        and "测" in short.answer
        and "杭州" not in short.answer
        and "带伞" not in short.answer,
        "周报追问异常",
    )

    today, _ = ask("w1", "那今天呢？")
    check_weather(today, "今天")

    for window, wanted, other in (("w1", "带伞", "周报"), ("w2", "周报", "带伞")):
        listing, _ = ask(window, "列出我的待办。")
        check(
            any(e["call"]["arguments"].get("action") == "list" for e in listing.events),
            "待办未重新读取",
        )
        check(wanted in listing.answer and other not in listing.answer, "待办隔离异常")

    done, _ = ask("w1", "把带伞那条标记为完成。")
    check(items("w1") == [{"text": "出门带伞", "done": 1}], "恢复后完成待办失败")
    check(items("w2") == [{"text": "周五发周报", "done": 0}], "其他会话被修改")

    calc, actions = ask("calc", "算一下 18×7，再把结果记到待办。")
    check(actions[:2] == ["calculator", "todo"], "未依次使用计算器和待办")
    check(calc.events[0]["result"]["data"]["value"] == "126", "乘积错误")
    check(
        len(items("calc")) == 1 and "126" in items("calc")[0]["text"] and "126" in calc.answer,
        "计算结果未写入或未正确回答",
    )

    search, actions = ask("search", "请用搜索工具查一下 SQLite，并根据搜索结果简短回答。")
    check(
        "search" in actions
        and "sqlite" in search.answer.lower()
        and any(
            e["result"]["data"].get("hits") for e in search.events if e["call"]["name"] == "search"
        ),
        "资料检索异常",
    )
    print(f"PASS turns={turns} model_requests={requests}", flush=True)


def pace_requests():
    """仅给批量验收限速，不拦截响应，不重试已执行的操作。"""
    last = None

    def wait(request):
        nonlocal last
        if last is not None:
            time.sleep(max(0, 6.1 - (time.monotonic() - last)))
        last = time.monotonic()

    return wait


def main():
    try:
        settings = Settings.load("live", local_path=LOCAL_ENV)
        with (
            TemporaryDirectory() as folder,
            httpx.Client(event_hooks={"request": [pace_requests()]}) as client,
        ):
            verify(settings, client, Path(folder) / "test.db")
    except ValueError as exc:
        raise SystemExit(f"FAIL {exc}") from None


if __name__ == "__main__":
    main()
