from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    reason_summary: str | None = Field(default=None, max_length=100)


class Call(Decision):
    type: Literal["tool_call"]
    name: str = Field(min_length=1)
    arguments: dict


class Final(Decision):
    type: Literal["final"]
    answer: str = Field(min_length=1)


adapter = TypeAdapter(Annotated[Call | Final, Field(discriminator="type")])
