"""Проверяемый DAG для инженерных задач.

Процессный запуск намеренно вынесен за интерфейс SandboxBackend: локальный
subprocess нельзя считать границей безопасности.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import shutil
import sqlite3
import tempfile
import time
import uuid
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Literal, Protocol, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator

from experiment_auditor import __version__
from experiment_auditor.provenance import source_fingerprint


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class AcceptanceCriterion(ContractModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    description: str = Field(min_length=1, max_length=2000)
    verification_step: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    verification_command_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_]{1,80}$")


class TaskStep(ContractModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    role: Literal["researcher", "implementer", "verifier", "reviewer"]
    objective: str = Field(min_length=1, max_length=2000)
    depends_on: list[str] = Field(default_factory=list)
    allowed_tools: list[Literal["read_file", "search", "apply_patch", "run_tests", "git_diff"]]
    write_paths: list[str] = Field(default_factory=list)
    command_ids: list[str] = Field(default_factory=list)
    max_retries: int = Field(default=0, ge=0, le=1)
    repair_on_verifier_failure: bool = False

    @model_validator(mode="after")
    def safe_write_scope(self) -> TaskStep:
        normalized: set[str] = set()
        for item in self.write_paths:
            path = Path(item)
            if path.is_absolute() or not item or ".." in path.parts or item.startswith("."):
                raise ValueError(f"Invalid write scope: {item}")
            normalized.add(path.as_posix().rstrip("/"))
        if len(normalized) != len(self.write_paths):
            raise ValueError("Write scopes must be unique")
        return self


class TaskContract(ContractModel):
    task_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    goal: str = Field(min_length=1, max_length=8000)
    inputs: list[str] = Field(min_length=1, max_length=50)
    protected_inputs: list[str] = Field(default_factory=list, max_length=50)
    constraints: list[str] = Field(default_factory=list, max_length=30)
    acceptance_criteria: list[AcceptanceCriterion] = Field(min_length=1, max_length=30)
    steps: list[TaskStep] = Field(min_length=1, max_length=30)
    max_wall_time_seconds: int = Field(default=1800, ge=1, le=86400)
    max_agents: int = Field(default=3, ge=1, le=12)

    @model_validator(mode="after")
    def safe_inputs(self) -> TaskContract:
        for item in self.inputs:
            path = Path(item)
            if path.is_absolute() or not item or ".." in path.parts or item.startswith("."):
                raise ValueError(f"Invalid input path: {item}")
        if len(set(self.inputs)) != len(self.inputs):
            raise ValueError("Input paths must be unique")
        if len(set(self.protected_inputs)) != len(self.protected_inputs):
            raise ValueError("Protected inputs must be unique")
        for item in self.protected_inputs:
            if item not in self.inputs:
                raise ValueError(f"Protected input must be declared as an input: {item}")
        return self

    @model_validator(mode="after")
    def validate_plan(self) -> TaskContract:
        by_id = {step.id: step for step in self.steps}
        if len(by_id) != len(self.steps):
            raise ValueError("Step IDs must be unique")
        criterion_ids = [item.id for item in self.acceptance_criteria]
        if len(set(criterion_ids)) != len(criterion_ids):
            raise ValueError("Acceptance criterion IDs must be unique")
        if len([s for s in self.steps if s.role == "implementer"]) > self.max_agents:
            raise ValueError("Plan exceeds max_agents")
        implementers = [step for step in self.steps if step.role == "implementer"]
        protected = set(self.protected_inputs)
        protected.update(
            item
            for item in self.inputs
            if "tests" in Path(item).parts or Path(item).name.startswith("test_")
        )
        for implementer in implementers:
            for scope in implementer.write_paths:
                if any(
                    scope == item or scope.startswith(f"{item}/") or item.startswith(f"{scope}/")
                    for item in protected
                ):
                    raise ValueError("Implementer write scope overlaps a protected input")
        verifiers = [step for step in self.steps if step.role == "verifier"]
        if implementers and not verifiers:
            raise ValueError("Plans with implementers require an independent verifier")
        for step in self.steps:
            if not step.command_ids:
                raise ValueError(f"Step {step.id} must declare at least one executable command")
            if any(not command.isidentifier() for command in step.command_ids):
                raise ValueError(f"Step {step.id} command IDs must be identifiers")
            if len(set(step.depends_on)) != len(step.depends_on) or step.id in step.depends_on:
                raise ValueError(f"Invalid dependencies for step {step.id}")
            if any(dep not in by_id for dep in step.depends_on):
                raise ValueError(f"Unknown dependency in step {step.id}")
            if step.role != "implementer" and step.write_paths:
                raise ValueError(f"Only implementers may write files: {step.id}")
            if step.role != "implementer" and step.repair_on_verifier_failure:
                raise ValueError(
                    f"Only implementers may receive verifier repair feedback: {step.id}"
                )
            if step.role == "implementer" and "apply_patch" not in step.allowed_tools:
                raise ValueError(f"Implementer must have apply_patch capability: {step.id}")
            if step.role == "implementer" and not step.write_paths:
                raise ValueError(f"Implementer needs an explicit write scope: {step.id}")
        for left_index, left in enumerate(implementers):
            for right in implementers[left_index + 1 :]:
                left_dependencies = self._transitive_dependencies(left.id, by_id)
                right_dependencies = self._transitive_dependencies(right.id, by_id)
                ordered = left.id in right_dependencies or right.id in left_dependencies
                for a in left.write_paths:
                    for b in right.write_paths:
                        overlaps = a == b or a.startswith(f"{b}/") or b.startswith(f"{a}/")
                        if overlaps and not ordered:
                            raise ValueError(
                                "Overlapping implementers must be ordered by a dependency"
                            )
        for verifier in verifiers:
            dependencies = self._transitive_dependencies(verifier.id, by_id)
            if any(step.id not in dependencies for step in implementers):
                raise ValueError("Verifier must depend on every implementer")
        criterion_commands: set[tuple[str, str]] = set()
        for criterion in self.acceptance_criteria:
            criterion_step = by_id.get(criterion.verification_step)
            if criterion_step is None or criterion_step.role != "verifier":
                raise ValueError(f"Criterion {criterion.id} must map to a verifier step")
            command_id = criterion.verification_command_id
            if command_id is None:
                if len(criterion_step.command_ids) != 1:
                    raise ValueError(f"Criterion {criterion.id} must identify one verifier command")
                command_id = criterion_step.command_ids[0]
            if command_id not in criterion_step.command_ids:
                raise ValueError(f"Criterion {criterion.id} references an unknown verifier command")
            key = (criterion_step.id, command_id)
            if key in criterion_commands:
                raise ValueError("Each acceptance criterion needs a distinct verifier command")
            criterion_commands.add(key)
        self.topological_order()
        return self

    @staticmethod
    def _transitive_dependencies(step_id: str, by_id: dict[str, TaskStep]) -> set[str]:
        found: set[str] = set()
        pending = list(by_id[step_id].depends_on)
        while pending:
            current = pending.pop()
            if current not in found:
                found.add(current)
                pending.extend(by_id[current].depends_on)
        return found

    def topological_order(self) -> list[str]:
        by_id = {step.id: step for step in self.steps}
        incoming = {step.id: set(step.depends_on) for step in self.steps}
        ready = deque(step.id for step in self.steps if not incoming[step.id])
        order: list[str] = []
        while ready:
            current = ready.popleft()
            order.append(current)
            for step in self.steps:
                if current in incoming[step.id]:
                    incoming[step.id].remove(current)
                    if not incoming[step.id]:
                        ready.append(step.id)
        if len(order) != len(by_id):
            raise ValueError("Plan contains a dependency cycle")
        return order

    def fingerprint(self) -> str:
        raw = self.model_dump_json().encode()
        return hashlib.sha256(raw).hexdigest()


class CommandResult(ContractModel):
    command_id: str
    exit_code: int
    stdout: str
    stderr: str
    duration_seconds: float


class SandboxBackend(Protocol):
    """Выполнение шага в VM/container с сетевой и файловой политикой на уровне ОС."""

    def execute(
        self, task: TaskContract, step: TaskStep, workspace: Path, timeout_seconds: int
    ) -> list[CommandResult]: ...


def plan_task(contract: TaskContract) -> dict[str, object]:
    return {
        "task_id": contract.task_id,
        "fingerprint": contract.fingerprint(),
        "order": contract.topological_order(),
        "dependencies": {step.id: step.depends_on for step in contract.steps},
        "acceptance_criteria": [
            item.model_dump(mode="json") for item in contract.acceptance_criteria
        ],
        "parallel_groups": _parallel_groups(contract),
    }


def _parallel_groups(contract: TaskContract) -> list[list[str]]:
    """Возвращает уровни DAG; исполнение может параллелить только внутри уровня."""
    by_id = {step.id: step for step in contract.steps}
    completed: set[str] = set()
    groups: list[list[str]] = []
    while len(completed) < len(by_id):
        ready = sorted(
            step_id
            for step_id, step in by_id.items()
            if step_id not in completed and set(step.depends_on) <= completed
        )
        if not ready:
            raise ValueError("Plan contains a dependency cycle")
        groups.append(ready)
        completed.update(ready)
    return groups


class Harness:
    def __init__(
        self,
        contract: TaskContract,
        project: Path,
        artifacts: Path,
        sandbox: SandboxBackend,
    ) -> None:
        self.contract = contract
        self.project = project.resolve(strict=True)
        self.artifacts = artifacts.resolve()
        self.sandbox = sandbox
        validator = getattr(sandbox, "validate", None)
        if callable(validator):
            validator(contract)
        self.run_dir = self.artifacts / "tasks" / contract.task_id
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.artifacts / "task-store.sqlite"
        self._initialize_store()
        self.input_manifest = self._input_manifest()
        manifest_path = self.run_dir / "input-manifest.json"
        if manifest_path.exists():
            if json.loads(manifest_path.read_text()) != self.input_manifest:
                raise ValueError("Task input content changed; use a new task ID")
        else:
            self._save("input-manifest.json", self.input_manifest)

    def _input_manifest(self) -> dict[str, str]:
        result: dict[str, str] = {}
        for relative in self.contract.inputs:
            requested = self.project / relative
            if requested.is_symlink():
                raise ValueError(f"Input is a symlink: {relative}")
            source = requested.resolve(strict=True)
            if not source.is_relative_to(self.project):
                raise ValueError(f"Input escapes project: {relative}")
            paths = [source] if source.is_file() else sorted(source.rglob("*"))
            for path in paths:
                if path.is_symlink():
                    raise ValueError(f"Input contains a symlink: {relative}")
                key = path.relative_to(self.project).as_posix()
                if path.is_file():
                    result[key] = hashlib.sha256(path.read_bytes()).hexdigest()
                elif path.is_dir():
                    result[key + "/"] = "directory"
        return result

    def _initialize_store(self) -> None:
        with sqlite3.connect(self.db_path) as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS tasks "
                "(task_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, status TEXT NOT NULL, "
                "updated_at REAL NOT NULL)"
            )
            row = db.execute(
                "SELECT fingerprint, status FROM tasks WHERE task_id=?",
                (self.contract.task_id,),
            ).fetchone()
            if row and row[0] != self.contract.fingerprint():
                raise ValueError("Task ID already exists with a different contract")
            if not row:
                db.execute(
                    "INSERT INTO tasks VALUES (?, ?, ?, ?)",
                    (self.contract.task_id, self.contract.fingerprint(), "SPECIFIED", time.time()),
                )

    def _stored_status(self) -> str:
        with sqlite3.connect(self.db_path) as db:
            row = db.execute(
                "SELECT status FROM tasks WHERE task_id=?", (self.contract.task_id,)
            ).fetchone()
        if row is None:
            raise ValueError("Task store entry disappeared")
        return str(row[0])

    def _save(self, name: str, value: object) -> None:
        target = self.run_dir / name
        raw = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).encode()
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
        temporary = Path(temporary_name)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(target)
        finally:
            if temporary.exists():
                temporary.unlink()

    def _workspace(self, step: TaskStep) -> Path:
        root = self.run_dir / "workspaces" / step.id
        fresh = not root.exists()
        staging = root.with_name(f".{step.id}.{uuid.uuid4().hex}.tmp") if fresh else root
        if fresh:
            staging.mkdir(parents=True)
        try:
            if self._input_manifest() != self.input_manifest:
                raise ValueError("Task input content changed during execution")
            self._populate_workspace(step, staging, fresh=fresh)
            if self._input_manifest() != self.input_manifest:
                raise ValueError("Task input content changed during workspace copy")
            if fresh:
                staging.replace(root)
        except Exception:
            if fresh:
                shutil.rmtree(staging)
            raise
        return root.resolve(strict=True)

    def _populate_workspace(self, step: TaskStep, root: Path, *, fresh: bool) -> None:
        if fresh:
            for relative in self.contract.inputs:
                requested = self.project / relative
                if requested.is_symlink():
                    raise ValueError(f"Input escapes project or is a symlink: {relative}")
                source = requested.resolve(strict=True)
                if not source.is_relative_to(self.project):
                    raise ValueError(f"Input escapes project: {relative}")
                destination = root / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                if source.is_dir():
                    if any(path.is_symlink() for path in source.rglob("*")):
                        raise ValueError(f"Input directory contains a symlink: {relative}")
                    shutil.copytree(source, destination)
                elif source.is_file():
                    shutil.copy2(source, destination)
                else:
                    raise ValueError(f"Input is not a regular file or directory: {relative}")
        if fresh or step.role == "verifier":
            ancestors = TaskContract._transitive_dependencies(
                step.id, {item.id: item for item in self.contract.steps}
            )
            # Порядок DAG сохраняет последнюю правку при зависимых пересекающихся scopes.
            ordered_steps = {item.id: item for item in self.contract.steps}
            for step_id in self.contract.topological_order():
                implementer = ordered_steps[step_id]
                if implementer.role != "implementer" or implementer.id not in ancestors:
                    continue
                source_root = self.run_dir / "workspaces" / implementer.id
                for scope in implementer.write_paths:
                    source = source_root / scope
                    if not source.exists():
                        continue
                    if source.is_symlink() or (
                        source.is_dir() and any(item.is_symlink() for item in source.rglob("*"))
                    ):
                        raise ValueError(f"Implementer scope contains a symlink: {scope}")
                    destination = root / scope
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    if source.is_dir():
                        if destination.exists():
                            shutil.rmtree(destination)
                        shutil.copytree(source, destination)
                    elif source.is_file():
                        shutil.copy2(source, destination)

    def _execute_step(
        self,
        step: TaskStep,
        workspace: Path,
        remaining: int,
        previous_attempts: list[dict[str, object]] | None = None,
        retry_limit: int | None = None,
    ) -> dict[str, object]:
        attempts = list(previous_attempts or [])
        maximum_retries = step.max_retries if retry_limit is None else retry_limit
        for attempt in range(len(attempts), maximum_retries + 1):
            if attempt:
                self._save_workspace_artifact(
                    workspace / ".harness" / "retry-feedback.json",
                    {
                        "last_failure": self._compact_failure(
                            {"status": "failed", "attempts": attempts}
                        ),
                        "instruction": "Correct the failure and stay within the same write scope.",
                    },
                )
            try:
                results = self.sandbox.execute(self.contract, step, workspace, remaining)
            except Exception as exc:  # Ошибка sandbox никогда не считается успехом.
                attempts.append({"attempt": attempt, "error": f"{type(exc).__name__}: {exc}"})
                break
            returned_ids = [result.command_id for result in results]
            if sorted(returned_ids) != sorted(step.command_ids):
                attempts.append(
                    {
                        "attempt": attempt,
                        "error": "Sandbox backend did not return the declared command set",
                        "expected_commands": step.command_ids,
                        "returned_commands": returned_ids,
                    }
                )
                break
            encoded = [result.model_dump(mode="json") for result in results]
            failed = [result for result in results if result.exit_code != 0]
            attempts.append({"attempt": attempt, "commands": encoded, "passed": not failed})
            if not failed:
                break
        passed = bool(attempts and attempts[-1].get("passed") is True)
        return {
            "status": "passed" if passed else "failed",
            "attempts": attempts,
            "commands": [
                command
                for attempt_result in attempts
                for command in cast(list[dict[str, object]], attempt_result.get("commands", []))
            ],
        }

    @staticmethod
    def _compact_failure(result: dict[str, object]) -> dict[str, object]:
        attempts = cast(list[dict[str, object]], result.get("attempts", []))
        last = attempts[-1] if attempts else {}
        commands = cast(list[dict[str, object]], last.get("commands", []))
        return {
            "status": result.get("status"),
            "error": last.get("error"),
            "commands": [
                {
                    "command_id": item.get("command_id"),
                    "exit_code": item.get("exit_code"),
                    "stdout": str(item.get("stdout", ""))[-4000:],
                    "stderr": str(item.get("stderr", ""))[-4000:],
                }
                for item in commands
            ],
        }

    def run(self, *, resume: bool = False) -> dict[str, object]:
        started = time.monotonic()
        stored_status = self._stored_status()
        if resume and stored_status != "RUNNING":
            raise ValueError("No interrupted run exists for this task")
        if not resume and stored_status != "SPECIFIED":
            raise ValueError("Run exists; use resume or a new task ID")
        step_state_dir = self.run_dir / "runs" / "steps"
        saved_steps: dict[str, dict[str, object]] = {}
        if step_state_dir.exists():
            for step in self.contract.steps:
                path = step_state_dir / f"{step.id}.json"
                if path.exists():
                    saved_steps[step.id] = json.loads(path.read_text())
        if saved_steps and not resume:
            raise ValueError("Task has saved step results; use resume or a new task ID")
        verdict_path = self.run_dir / "verdict.json"
        if resume and verdict_path.exists():
            verdict = json.loads(verdict_path.read_text())
            if verdict.get("task_id") != self.contract.task_id:
                raise ValueError("Stored verdict belongs to another task")
            stored_outcome = str(verdict["status"]).upper()
            with sqlite3.connect(self.db_path) as db:
                db.execute(
                    "UPDATE tasks SET status=?, updated_at=? WHERE task_id=?",
                    (stored_outcome, time.time(), self.contract.task_id),
                )
            return cast(dict[str, object], verdict)
        with sqlite3.connect(self.db_path) as db:
            db.execute(
                "UPDATE tasks SET status=?, updated_at=? WHERE task_id=?",
                ("RUNNING", time.time(), self.contract.task_id),
            )
        self._save("spec.json", self.contract.model_dump(mode="json"))
        plan = plan_task(self.contract)
        self._save("plan.json", plan)
        metadata_path = self.run_dir / "run-metadata.json"
        if not metadata_path.exists():
            worker = getattr(self.sandbox, "worker", None)
            worker_hash = (
                hashlib.sha256(worker.read_bytes()).hexdigest()
                if isinstance(worker, Path) and worker.is_file()
                else None
            )
            adapter_source = inspect.getsourcefile(type(self.sandbox))
            adapter_path = Path(adapter_source) if adapter_source else None
            adapter_hash = (
                hashlib.sha256(adapter_path.read_bytes()).hexdigest()
                if adapter_path and adapter_path.is_file()
                else None
            )
            self._save(
                "run-metadata.json",
                {
                    "run_id": uuid.uuid4().hex,
                    "task_id": self.contract.task_id,
                    "harness_version": __version__,
                    "source_sha256": source_fingerprint(),
                    "worker_sha256": worker_hash,
                    "sandbox_adapter_sha256": adapter_hash,
                    "input_manifest_sha256": hashlib.sha256(
                        json.dumps(self.input_manifest, sort_keys=True).encode()
                    ).hexdigest(),
                    "rights": {
                        step.id: {
                            "allowed_tools": step.allowed_tools,
                            "command_ids": step.command_ids,
                            "write_paths": step.write_paths,
                        }
                        for step in self.contract.steps
                    },
                    "cost_usd": None,
                },
            )
        by_id = {step.id: step for step in self.contract.steps}
        step_results: dict[str, dict[str, object]] = dict(saved_steps)
        all_commands: list[dict[str, object]] = [
            command
            for result in saved_steps.values()
            for command in cast(list[dict[str, object]], result.get("commands", []))
        ]
        status = "ACCEPTED"
        for group in _parallel_groups(self.contract):
            if time.monotonic() - started > self.contract.max_wall_time_seconds:
                status = "BLOCKED"
                for step_id in group:
                    step_results[step_id] = {
                        "status": "timeout",
                        "reason": "Task wall-time budget exceeded",
                        "commands": [],
                    }
                break
            runnable: list[TaskStep] = []
            for step_id in group:
                step = by_id[step_id]
                saved = step_results.get(step_id)
                if saved and saved.get("status") == "passed":
                    continue
                dependency_failed = any(
                    step_results.get(dep, {}).get("status") != "passed" for dep in step.depends_on
                )
                if dependency_failed and step.role != "verifier":
                    step_results[step_id] = {
                        "status": "skipped",
                        "reason": "Dependency did not pass",
                        "commands": [],
                    }
                    status = "REJECTED"
                else:
                    runnable.append(step)
            with ThreadPoolExecutor(
                max_workers=min(self.contract.max_agents, max(1, len(runnable)))
            ) as executor:
                futures = {}
                for step in runnable:
                    workspace = self._workspace(step)
                    dependencies = TaskContract._transitive_dependencies(step.id, by_id)
                    dependency_artifacts = {
                        dependency: step_results[dependency]
                        for dependency in sorted(dependencies)
                        if dependency in step_results
                    }
                    dependency_dir = workspace / ".harness"
                    dependency_dir.mkdir(exist_ok=True)
                    self._save_workspace_artifact(
                        dependency_dir / "dependencies.json", dependency_artifacts
                    )
                    futures[
                        executor.submit(
                            self._execute_step,
                            step,
                            workspace,
                            max(
                                1,
                                int(
                                    self.contract.max_wall_time_seconds
                                    - (time.monotonic() - started)
                                ),
                            ),
                            cast(
                                list[dict[str, object]],
                                step_results.get(step.id, {}).get("attempts") or [],
                            ),
                        )
                    ] = step
                for future in as_completed(futures):
                    step = futures[future]
                    try:
                        result = future.result()
                    except Exception as exc:
                        result = {
                            "status": "failed",
                            "attempts": [],
                            "commands": [],
                            "error": f"{type(exc).__name__}: {exc}",
                        }
                    step_results[step.id] = result
                    all_commands.extend(cast(list[dict[str, object]], result.get("commands", [])))
                    self._save(f"runs/steps/{step.id}.json", result)
                    if result["status"] != "passed":
                        status = "REJECTED"
            self._save("runs/latest.json", {"steps": step_results, "commands": all_commands})
        failed_verifiers = [
            step
            for step in self.contract.steps
            if step.role == "verifier" and step_results.get(step.id, {}).get("status") != "passed"
        ]
        implementers = [step for step in self.contract.steps if step.role == "implementer"]
        repairable = [
            step
            for step in implementers
            if step.repair_on_verifier_failure
            and step_results.get(step.id, {}).get("status") == "passed"
            and len(
                cast(
                    list[dict[str, object]],
                    step_results.get(step.id, {}).get("attempts", []),
                )
            )
            <= step.max_retries
        ]
        all_implementers_passed = all(
            step_results.get(step.id, {}).get("status") == "passed" for step in implementers
        )
        if failed_verifiers and repairable and all_implementers_passed and status != "BLOCKED":
            verification_feedback = {
                verifier.id: self._compact_failure(step_results.get(verifier.id, {}))
                for verifier in failed_verifiers
            }
            for step in repairable:
                workspace = self._workspace(step)
                self._save_workspace_artifact(
                    workspace / ".harness" / "retry-feedback.json",
                    {
                        "verification_failures": verification_feedback,
                        "instruction": (
                            "Use the verifier output to correct your implementation within your "
                            "existing write scope. This is the single bounded repair pass."
                        ),
                    },
                )
                previous = step_results.get(step.id, {})
                result = self._execute_step(
                    step,
                    workspace,
                    max(
                        1,
                        int(self.contract.max_wall_time_seconds - (time.monotonic() - started)),
                    ),
                    cast(list[dict[str, object]], previous.get("attempts", [])),
                )
                step_results[step.id] = result
                all_commands.extend(cast(list[dict[str, object]], result.get("commands", [])))
                self._save(f"runs/steps/{step.id}.json", result)
            for verifier in failed_verifiers:
                workspace = self._workspace(verifier)
                dependencies = TaskContract._transitive_dependencies(verifier.id, by_id)
                self._save_workspace_artifact(
                    workspace / ".harness" / "dependencies.json",
                    {
                        dependency: step_results[dependency]
                        for dependency in sorted(dependencies)
                        if dependency in step_results
                    },
                )
                previous = step_results.get(verifier.id, {})
                result = self._execute_step(
                    verifier,
                    workspace,
                    max(
                        1,
                        int(self.contract.max_wall_time_seconds - (time.monotonic() - started)),
                    ),
                    cast(list[dict[str, object]], previous.get("attempts", [])),
                    retry_limit=1,
                )
                step_results[verifier.id] = result
                all_commands.extend(cast(list[dict[str, object]], result.get("commands", [])))
                self._save(f"runs/steps/{verifier.id}.json", result)
            self._save("runs/latest.json", {"steps": step_results, "commands": all_commands})
        criteria_results = []
        for criterion in self.contract.acceptance_criteria:
            verifier = by_id[criterion.verification_step]
            command_id = criterion.verification_command_id or verifier.command_ids[0]
            attempts = cast(
                list[dict[str, object]], step_results.get(verifier.id, {}).get("attempts", [])
            )
            commands = cast(
                list[dict[str, object]],
                attempts[-1].get("commands", []) if attempts else [],
            )
            matching = [item for item in commands if item.get("command_id") == command_id]
            passed = bool(matching and matching[-1].get("exit_code") == 0)
            criteria_results.append(
                {
                    "id": criterion.id,
                    "command_id": command_id,
                    "result": "passed" if passed else "failed",
                    "evidence": f"runs/latest.json#/steps/{verifier.id}/commands",
                }
            )
        if any(item["result"] != "passed" for item in criteria_results) and status != "BLOCKED":
            status = "REJECTED"
        elif status != "BLOCKED" and all(
            result.get("status") == "passed" for result in step_results.values()
        ):
            status = "ACCEPTED"
        prompt_tokens = 0
        completion_tokens = 0
        unknown_usage = 0
        for command in all_commands:
            raw = command.get("stdout")
            if not isinstance(raw, str) or not raw.startswith("{"):
                continue
            try:
                model_call = json.loads(raw).get("model_call")
            except (json.JSONDecodeError, AttributeError):
                continue
            if not isinstance(model_call, dict):
                continue
            prompt = model_call.get("prompt_tokens")
            completion = model_call.get("completion_tokens")
            if isinstance(prompt, int) and isinstance(completion, int):
                prompt_tokens += prompt
                completion_tokens += completion
            else:
                unknown_usage += 1
        retry_count = sum(
            max(0, len(cast(list[object], result.get("attempts", []))) - 1)
            for result in step_results.values()
        )
        verdict = {
            "task_id": self.contract.task_id,
            "status": status.lower(),
            "execution_backend": getattr(self.sandbox, "name", type(self.sandbox).__name__),
            "criteria": criteria_results,
            "commands": all_commands,
            "known_limitations": getattr(
                self.sandbox,
                "known_limitations",
                [
                    "Sandbox backend isolation and tool enforcement "
                    "were not independently inspected."
                ],
            ),
            "duration_seconds": round(time.monotonic() - started, 3),
            "tool_calls": len(all_commands),
            "retry_count": retry_count,
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "unknown_model_calls": unknown_usage,
            },
            "cost_usd": None,
            "cost_reason": "Local inference has no configured monetary tariff",
        }
        self._save("verdict.json", verdict)
        with sqlite3.connect(self.db_path) as db:
            db.execute(
                "UPDATE tasks SET status=?, updated_at=? WHERE task_id=?",
                (status, time.time(), self.contract.task_id),
            )
        return verdict

    @staticmethod
    def _save_workspace_artifact(path: Path, value: object) -> None:
        raw = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2).encode()
        temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
        with temporary.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
