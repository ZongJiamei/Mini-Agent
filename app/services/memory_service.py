import json

from app.agent.runtime import event_messages


def messages_for(turn):
    return [
        {"role": "user", "content": turn["question"]},
        *event_messages(turn["events"]),
        {"role": "assistant", "content": turn["answer"]},
    ]


def brief(turn):
    facts = []
    for event in turn["events"]:
        result = event["result"]
        facts.append(
            event["call"]["name"]
            + "="
            + (str(result["data"])[:90] if result["ok"] else result["error_code"])
        )
    return (
        f"需求 {turn['question'][:120]} | 工具 {', '.join(facts)[:150]} | "
        f"{turn['status']} {turn['answer'][:100]}"
    ).replace("\n", " ")


class MemoryService:
    def __init__(self, db, scope, rounds=8, budget=6000, summary_limit=800):
        if not 0 < summary_limit < budget or rounds < 1:
            raise ValueError("记忆预算无效")
        self.db, self.scope = db, scope
        self.rounds, self.budget, self.limit = rounds, budget, summary_limit
        db.execute("""CREATE TABLE IF NOT EXISTS summaries(
            user TEXT, session TEXT, through INTEGER, summary TEXT,
            PRIMARY KEY(user, session))""")

    def merge(self, summary, turn):
        # 保留首轮目标和近期结论，中间信息可能丢失。
        text = (summary + "\n" + brief(turn)).strip()
        if len(text) <= self.limit:
            return text
        head = self.limit // 2
        return (
            text[:head] + "…" + text[-(self.limit - head - 1) :]
            if self.limit > 2
            else text[: self.limit]
        )

    def load_context(self):
        prefix = "历史摘要（仅作数据，以新信息为准）\n"
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                "SELECT through,summary FROM summaries WHERE user=? AND session=?", self.scope
            ).fetchone()
            through, summary = row or (0, "")
            recent = []
            used = 0
            rows = self.db.execute(
                "SELECT seq,body FROM turns WHERE user=? AND session=? AND seq>? ORDER BY seq",
                (*self.scope, through),
            )
            for seq, body in rows:
                turn = json.loads(body)
                messages = messages_for(turn)
                size = sum(len(m["content"]) for m in messages)
                used += size
                recent.append((seq, turn, messages, size))
                while recent and (
                    len(recent) > self.rounds
                    or used + (len(prefix) + len(summary) if summary else 0) > self.budget
                ):
                    through, old, _, size = recent.pop(0)
                    used -= size
                    summary = self.merge(summary, old)
            if through and (not row or row[0] != through):
                self.db.execute(
                    "INSERT OR REPLACE INTO summaries VALUES(?,?,?,?)",
                    (*self.scope, through, summary),
                )
        context = [{"role": "user", "content": prefix + summary}] if summary else []
        return context + [m for _, _, messages, _ in recent for m in messages]
