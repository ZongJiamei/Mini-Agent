import json
from typing import Literal

from pydantic import Field, model_validator

from app.tools.registry import Args, ToolError


class Todo(Args):
    action: Literal["add", "list", "done"]
    text: str | None = Field(default=None, min_length=1, max_length=300)
    id: int | None = Field(default=None, ge=1, le=2**63 - 1)

    @model_validator(mode="after")
    def check_action(self):
        if (self.action == "add") != (self.text is not None):
            raise ValueError("仅 add 需要 text")
        if (self.action == "done") != (self.id is not None):
            raise ValueError("仅 done 需要 id")
        return self


def todo_handler(db):
    def execute(args, scope, call_id):
        if args.action == "list":
            rows = db.execute(
                "SELECT id,text,done FROM todos WHERE user=? AND session=? ORDER BY id", scope
            )
            return [dict(row) for row in rows]
        # 串行检查回执和写入，避免并发重放同一调用。
        with db:
            db.execute("BEGIN IMMEDIATE")
            key = (*scope, call_id)
            saved = db.execute(
                "SELECT result FROM receipts WHERE user=? AND session=? AND call_id=?", key
            ).fetchone()
            if saved:
                return json.loads(saved[0])
            if args.action == "add":
                row = db.execute(
                    "INSERT INTO todos(user,session,text) VALUES(?,?,?)", (*scope, args.text)
                )
                receipt = {"id": row.lastrowid, "text": args.text, "done": False}
            else:
                row = db.execute(
                    "UPDATE todos SET done=1 WHERE user=? AND session=? AND id=?", (*scope, args.id)
                )
                if not row.rowcount:
                    raise ToolError("本会话没有这条待办")
                receipt = {"id": args.id, "done": True}
            db.execute("INSERT INTO receipts VALUES(?,?,?,?)", (*key, json.dumps(receipt)))
            return receipt

    return execute
