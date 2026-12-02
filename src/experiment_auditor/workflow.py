from __future__ import annotations

import hashlib
import sqlite3
import threading
from pathlib import Path
from typing import Any, TypedDict, TypeVar

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from experiment_auditor import __version__
from experiment_auditor.contracts import (
    Analysis,
    AuditTask,
    Decision,
    Judgment,
    ModelConfig,
    Report,
    canonical,
)
from experiment_auditor.llm import InferenceError, ModelClient
from experiment_auditor.memory import Memory
from experiment_auditor.provenance import source_fingerprint
from experiment_auditor.telemetry import Telemetry
from experiment_auditor.tools import ToolDenied, ToolGateway, write_artifact
from experiment_auditor.verifier import verify

T = TypeVar("T", bound=BaseModel)


class AuditState(TypedDict, total=False):
    task_hash: str
    evidence: dict[str, dict[str, Any]]
    gate: dict[str, Any]
    research: dict[str, Any]
    metrics: dict[str, Any]
    risks: dict[str, Any]
    report: dict[str, Any]
    judgment: dict[str, Any]
    errors: list[str]
    attempt: int
    outcome: str


class Auditor:
    def __init__(
        self,
        project: Path,
        corpus: Path,
        artifacts: Path,
        config: ModelConfig,
        client: ModelClient,
        telemetry: Telemetry,
        task: AuditTask,
    ) -> None:
        self.project, self.config = project, config
        self.client, self.telemetry, self.task = client, telemetry, task
        self.gateway = ToolGateway(corpus)
        self.directory = artifacts / "runs" / task.id
        self.directory.mkdir(parents=True, exist_ok=True)
        manifest = self.directory / "task.json"
        if manifest.exists() and manifest.read_text() != task.model_dump_json():
            raise ValueError("Run ID exists with a different task; use a new ID")
        manifest.write_text(task.model_dump_json())
        runtime_path = self.directory / "runtime.json"
        runtime = canonical(
            {
                "auditor_version": __version__,
                "package_source_sha256": source_fingerprint(),
                "models": config.model_dump(),
                "corpus_root": str(self.gateway.root),
                "prompts": {
                    role: hashlib.sha256(self.prompt(role).encode()).hexdigest()
                    for role in ("gate", "research", "metrics", "risks", "synthesis", "judge")
                },
            }
        )
        if runtime_path.exists() and runtime_path.read_text() != runtime:
            raise ValueError("Runtime model, corpus or prompt configuration changed; use a new ID")
        runtime_path.write_text(runtime)
        self.memory = Memory(artifacts / "memory.sqlite")
        self.call_lock = threading.Lock()
        self.db = sqlite3.connect(artifacts / "checkpoints.sqlite", check_same_thread=False)
        self.saver = SqliteSaver(self.db)
        self.graph = self.build()

    def close(self) -> None:
        self.memory.close()
        self.db.close()

    def prompt(self, role: str) -> str:
        parts: list[str] = []
        resources = self.project
        if not (resources / "prompts").is_dir():
            resources = Path(__file__).parent / "resources"
        for directory, name in [
            ("knowledge", "SOUL.md"),
            ("knowledge", "TOOLS.md"),
            ("knowledge", "MEMORY.md"),
            ("prompts", f"{role}.md"),
        ]:
            parts.append((resources / directory / name).read_text())
        for path in sorted((resources / "skills").glob("*.md")):
            parts.append(path.read_text())
        return "\n\n".join(parts)

    def call(self, role: str, payload: object, schema: type[T], *, strong: bool = False) -> T:
        model = (
            self.config.judge
            if role == "judge"
            else self.config.strong
            if strong
            else self.config.small
        )
        with self.call_lock:
            self.memory.reserve_call(
                self.task.id, self.task.fingerprint(), self.task.budget.max_model_calls
            )
        with self.telemetry.span(f"agent.{role}", run_id=self.task.id):
            return self.client.generate(
                model, role, self.prompt(role), payload, schema, self.task.budget.max_output_tokens
            )

    def gate(self, state: AuditState) -> AuditState:
        decision = self.call(
            "gate",
            {
                "task": self.task.model_dump(),
                "past_outcomes": self.memory.recent(),
                "known_facts": self.memory.search("protocol"),
            },
            Decision,
        )
        write_artifact(self.directory, "gate", "decision", decision.model_dump())
        self.telemetry.event("decision", run_id=self.task.id, **decision.model_dump())
        return {"gate": decision.model_dump()}

    def research(self, state: AuditState) -> AuditState:
        evidence: dict[str, dict[str, Any]] = {}
        tools = {"text": "read_source", "metrics": "read_metrics", "protocol": "inspect_protocol"}
        for source in self.task.sources:
            with self.telemetry.span("tool.read", run_id=self.task.id, source_id=source.id):
                try:
                    evidence[source.id] = self.gateway.call(tools[source.kind], source)
                except (ToolDenied, OSError, ValueError) as exc:
                    self.telemetry.event("tool_denied", run_id=self.task.id, reason=str(exc))
                    raise
        if len(canonical(evidence).encode()) > 120_000:
            raise ToolDenied("Combined source context exceeds 120000 bytes")
        result = self.call(
            "research", {"task": self.task.model_dump(), "evidence": evidence}, Analysis
        )
        self.check_citations(result, evidence)
        write_artifact(self.directory, "research", "analysis", result.model_dump())
        return {"evidence": evidence, "research": result.model_dump()}

    @staticmethod
    def check_citations(result: Analysis, evidence: dict[str, dict[str, Any]]) -> None:
        if not set(result.evidence_ids).issubset(evidence):
            raise ValueError("Analysis contains an unknown citation")

    def analyst(self, role: str, state: AuditState) -> AuditState:
        result = self.call(
            role,
            {
                "task": self.task.model_dump(),
                "evidence": state["evidence"],
                "research": state["research"],
            },
            Analysis,
        )
        self.check_citations(result, state["evidence"])
        write_artifact(self.directory, role, "analysis", result.model_dump())
        if role == "metrics":
            return {"metrics": result.model_dump()}
        return {"risks": result.model_dump()}

    def synthesize(self, state: AuditState) -> AuditState:
        attempt = state.get("attempt", 0)
        result = self.call(
            "synthesis",
            {
                "task": self.task.model_dump(),
                "evidence": state["evidence"],
                "metrics": state["metrics"],
                "risks": state["risks"],
                "previous_errors": state.get("errors", []),
            },
            Report,
            strong=True,
        )
        write_artifact(self.directory, "synthesis", f"report-{attempt}", result.model_dump())
        return {"report": result.model_dump()}

    def judge(self, state: AuditState) -> AuditState:
        judgment = self.call(
            "judge",
            {
                "task": self.task.model_dump(),
                "evidence": state["evidence"],
                "report": state["report"],
            },
            Judgment,
        )
        write_artifact(
            self.directory, "judge", f"judgment-{state.get('attempt', 0)}", judgment.model_dump()
        )
        return {"judgment": judgment.model_dump()}

    def verifier(self, state: AuditState) -> AuditState:
        # Источники перечитываются перед решением, чтобы смена файла во время inference не скрылась.
        for source in self.task.sources:
            self.gateway.read(source)
        errors = verify(
            self.task,
            state["evidence"],
            Report.model_validate(state["report"]),
            Judgment.model_validate(state["judgment"]),
        )
        attempt = state.get("attempt", 0)
        outcome = "ACCEPTED" if not errors else "REJECTED"
        write_artifact(
            self.directory, "verifier", f"verdict-{attempt}", {"outcome": outcome, "errors": errors}
        )
        return {"errors": errors, "attempt": attempt + 1, "outcome": outcome}

    def terminal(self, state: AuditState) -> AuditState:
        outcome = state.get("outcome", "REJECTED")
        if state.get("gate", {}).get("choice") == "ask_user":
            outcome = "NEEDS_INPUT"
        if outcome == "ACCEPTED":
            # Только детерминированно проверенные исходные факты попадают в long-term memory.
            for source in self.task.sources:
                self.memory.verify_fact(
                    f"{self.task.id}-{source.id}",
                    self.gateway.resolve(source.path),
                    {
                        "protocol": source.kind,
                        "sha256": source.sha256,
                        "evidence": state["evidence"][source.id],
                    },
                    expected_sha=source.sha256,
                )
        self.memory.episode(self.task.id, self.task.fingerprint(), outcome, state)
        self.telemetry.event("outcome", run_id=self.task.id, outcome=outcome)
        (self.directory / "result.json").write_text(canonical({**state, "outcome": outcome}))
        return {"outcome": outcome}

    def build(self) -> Any:
        graph = StateGraph(AuditState)
        graph.add_node("gate", self.gate)
        graph.add_node("research", self.research)
        graph.add_node("metrics", lambda state: self.analyst("metrics", state))
        graph.add_node("risks", lambda state: self.analyst("risks", state))
        graph.add_node("synthesis", self.synthesize)
        graph.add_node("judge", self.judge)
        graph.add_node("verifier", self.verifier)
        graph.add_node("terminal", self.terminal)
        graph.add_edge(START, "gate")
        graph.add_conditional_edges(
            "gate",
            lambda state: "research" if state["gate"]["allowed"] else "terminal",
            ["research", "terminal"],
        )
        graph.add_edge("research", "metrics")
        graph.add_edge("research", "risks")
        graph.add_edge(["metrics", "risks"], "synthesis")
        graph.add_edge("synthesis", "judge")
        graph.add_edge("judge", "verifier")
        graph.add_conditional_edges(
            "verifier",
            lambda state: (
                "synthesis"
                if state["errors"] and state["attempt"] <= self.task.budget.max_retries
                else "terminal"
            ),
            ["synthesis", "terminal"],
        )
        graph.add_edge("terminal", END)
        return graph.compile(checkpointer=self.saver)

    def run(self, *, resume: bool = False, pause_after_research: bool = False) -> dict[str, Any]:
        config = {"configurable": {"thread_id": self.task.id}}
        snapshot = self.graph.get_state(config)
        if resume and not snapshot.values:
            raise ValueError("No checkpoint exists for this task")
        if not resume and snapshot.values:
            raise ValueError("Run exists; use resume or a new task ID")
        if resume and snapshot.values.get("task_hash") != self.task.fingerprint():
            raise ValueError("Checkpoint task fingerprint differs")
        for source in self.task.sources:
            self.gateway.read(source)
        if resume and not snapshot.next:
            return dict(snapshot.values)
        with self.telemetry.span(
            "audit.run", run_id=self.task.id, task_hash=self.task.fingerprint()
        ):
            try:
                result = self.graph.invoke(
                    None if resume else {"task_hash": self.task.fingerprint(), "attempt": 0},
                    config,
                    interrupt_after=["research"] if pause_after_research else None,
                )
                return dict(result)
            except (InferenceError, ValueError, OSError) as exc:
                # Checkpoint сохраняется для resume, но сбой никогда не объявляется успехом.
                self.telemetry.event(
                    "run_error", run_id=self.task.id, error_type=type(exc).__name__, reason=str(exc)
                )
                self.memory.episode(
                    self.task.id, self.task.fingerprint(), "ERROR", {"error": str(exc)}
                )
                raise
