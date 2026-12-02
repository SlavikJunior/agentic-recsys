from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Source(StrictModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    path: str = Field(min_length=1, max_length=500)
    kind: Literal["text", "metrics", "protocol"]
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class Criterion(StrictModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    description: str = Field(min_length=1, max_length=2000)
    source_id: str
    pointer: str = ""
    expected: str | float | int | bool | None = None


class Budget(StrictModel):
    max_model_calls: int = Field(default=12, ge=6, le=30)
    max_output_tokens: int = Field(default=1200, ge=64, le=4096)
    max_retries: int = Field(default=1, ge=0, le=1)


class AuditTask(StrictModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    question: str = Field(min_length=1, max_length=8000)
    sources: list[Source] = Field(min_length=1, max_length=20)
    criteria: list[Criterion] = Field(min_length=1, max_length=20)
    budget: Budget = Field(default_factory=Budget)

    @model_validator(mode="after")
    def references(self) -> AuditTask:
        ids = [s.id for s in self.sources]
        ac_ids = [ac.id for ac in self.criteria]
        if len(ids) != len(set(ids)) or len(ac_ids) != len(set(ac_ids)):
            raise ValueError("Source and criterion IDs must be unique")
        if any(ac.source_id not in ids for ac in self.criteria):
            raise ValueError("Criterion references an unknown source")
        return self

    def fingerprint(self) -> str:
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()


def decision_schema(schema: dict[str, Any]) -> None:
    properties = schema["properties"]
    branches = []
    for choice in ("proceed", "reject", "ask_user"):
        branches.append(
            {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    **properties,
                    "choice": {"type": "string", "const": choice},
                    "allowed": {"type": "boolean", "const": choice == "proceed"},
                },
                "required": list(properties),
            }
        )
    # Полные ветви нужны grammar backend: properties + oneOf overlay поддерживается не всеми.
    schema.clear()
    schema.update({"title": "Decision", "oneOf": branches})


class Decision(StrictModel):
    model_config = ConfigDict(json_schema_extra=decision_schema)
    choice: Literal["proceed", "reject", "ask_user"]
    score: float = Field(ge=0.0, le=1.0, allow_inf_nan=False)
    allowed: bool
    reason: str = Field(min_length=1, max_length=1500)

    @model_validator(mode="after")
    def consistent(self) -> Decision:
        if self.allowed != (self.choice == "proceed"):
            raise ValueError("allowed must agree with choice")
        return self


class Analysis(StrictModel):
    findings: list[str] = Field(min_length=1, max_length=12)
    evidence_ids: list[str] = Field(min_length=1, max_length=20)
    risks: list[str] = Field(max_length=12)


class Claim(StrictModel):
    source_id: str
    pointer: str
    value: str | float | int | bool


class Coverage(StrictModel):
    criterion_id: str
    satisfied: bool
    evidence_ids: list[str] = Field(min_length=1)


class Report(StrictModel):
    summary: str = Field(min_length=1, max_length=5000)
    evidence_ids: list[str] = Field(min_length=1)
    claims: list[Claim] = Field(min_length=1, max_length=30)
    coverage: list[Coverage] = Field(min_length=1)
    limitations: list[str] = Field(min_length=1, max_length=15)


class Judgment(StrictModel):
    accepted: bool
    unsupported_claims: list[str]
    issues: list[str]

    @model_validator(mode="after")
    def consistency(self) -> Judgment:
        if self.accepted and (self.unsupported_claims or self.issues):
            raise ValueError("Accepted judgment cannot contain unresolved issues")
        return self


class ModelSpec(StrictModel):
    id: str = Field(min_length=1)
    family: str = Field(min_length=1)


class ModelConfig(StrictModel):
    base_url: str = "http://127.0.0.1:1234/v1"
    timeout_seconds: float = Field(default=180.0, gt=0, le=600)
    small: ModelSpec
    strong: ModelSpec
    judge: ModelSpec

    @model_validator(mode="after")
    def independent_judge(self) -> ModelConfig:
        if self.judge.family.casefold() in {
            self.small.family.casefold(),
            self.strong.family.casefold(),
        }:
            raise ValueError("Judge must belong to a different model family")
        if len({self.small.id, self.strong.id, self.judge.id}) != 3:
            raise ValueError("Three distinct model IDs are required")
        return self


def json_pointer(document: object, pointer: str) -> object:
    if not pointer:
        return document
    if not pointer.startswith("/"):
        raise ValueError("JSON pointer must be empty or start with /")
    current = document
    for part in pointer.split("/")[1:]:
        key = part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict):
            current = current[key]
        elif isinstance(current, list):
            if not key.isdecimal():
                raise ValueError("Invalid array index")
            current = current[int(key)]
        else:
            raise ValueError("JSON pointer traverses a scalar")
    return current


def canonical(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)
