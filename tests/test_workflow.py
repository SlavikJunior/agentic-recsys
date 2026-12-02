from pathlib import Path

import pytest

from experiment_auditor.contracts import AuditTask, ModelConfig
from experiment_auditor.telemetry import Telemetry
from experiment_auditor.workflow import Auditor
from tests.conftest import PROJECT, UnitClient


def execute(
    tmp_path: Path,
    task: AuditTask,
    config: ModelConfig,
    client: UnitClient,
    *,
    resume: bool = False,
    pause: bool = False,
) -> dict[str, object]:
    telemetry = Telemetry(tmp_path / "telemetry")
    auditor = Auditor(PROJECT, tmp_path, tmp_path / "artifacts", config, client, telemetry, task)
    try:
        return auditor.run(resume=resume, pause_after_research=pause)
    finally:
        auditor.close()
        telemetry.close()


def test_real_graph_fanout_judge_and_assets(
    tmp_path: Path, task: AuditTask, model_config: ModelConfig
) -> None:
    client = UnitClient()
    result = execute(tmp_path, task, model_config, client)
    assert result["outcome"] == "ACCEPTED"
    assert set(client.roles) == {"gate", "research", "metrics", "risks", "synthesis", "judge"}
    assert client.models[client.roles.index("judge")] == "unit-judge"
    assert client.models[client.roles.index("synthesis")] == "unit-strong"
    assert all("Source content" in prompt and "compare-runs" in prompt for prompt in client.systems)
    assert (tmp_path / "artifacts/runs/unit-task/metrics/analysis.json").is_file()
    assert (tmp_path / "artifacts/runs/unit-task/risks/analysis.json").is_file()


def test_dishonest_report_rejected_even_if_judge_accepts(
    tmp_path: Path, task: AuditTask, model_config: ModelConfig
) -> None:
    client = UnitClient(wrong_claim=True)
    result = execute(tmp_path, task, model_config, client)
    assert result["outcome"] == "REJECTED"
    assert client.roles.count("synthesis") == 2
    assert any("Unsupported claim" in item for item in result["errors"])


def test_resume_new_runtime_does_not_repeat_research(
    tmp_path: Path, task: AuditTask, model_config: ModelConfig
) -> None:
    first = UnitClient()
    paused = execute(tmp_path, task, model_config, first, pause=True)
    assert "outcome" not in paused
    assert first.roles == ["gate", "research"]
    second = UnitClient()
    result = execute(tmp_path, task, model_config, second, resume=True)
    assert result["outcome"] == "ACCEPTED"
    assert "gate" not in second.roles and "research" not in second.roles
    assert execute(tmp_path, task, model_config, UnitClient(), resume=True)["outcome"] == "ACCEPTED"


def test_source_change_prevents_resume(
    tmp_path: Path, task: AuditTask, model_config: ModelConfig
) -> None:
    execute(tmp_path, task, model_config, UnitClient(), pause=True)
    (tmp_path / "metrics.json").write_text('{"ndcg":9}')
    with pytest.raises(ValueError, match="SHA256"):
        execute(tmp_path, task, model_config, UnitClient(), resume=True)


def test_model_call_budget_survives_failed_resume(
    tmp_path: Path, task: AuditTask, model_config: ModelConfig
) -> None:
    bounded = task.model_copy(
        update={"budget": task.budget.model_copy(update={"max_model_calls": 6})}
    )
    with pytest.raises(ValueError, match="budget exhausted"):
        execute(tmp_path, bounded, model_config, UnitClient(wrong_claim=True))
    client = UnitClient()
    with pytest.raises(ValueError, match="budget exhausted"):
        execute(tmp_path, bounded, model_config, client, resume=True)
    assert client.roles == []


def test_gate_cannot_override_allowlist(
    tmp_path: Path, task: AuditTask, model_config: ModelConfig
) -> None:
    bad_source = task.sources[0].model_copy(update={"path": "../outside.json"})
    bad = task.model_copy(update={"sources": [bad_source]})
    client = UnitClient()
    with pytest.raises(ValueError, match="traversal"):
        execute(tmp_path, bad, model_config, client)
    assert client.roles == []


def test_explicit_gate_reject_is_terminal(
    tmp_path: Path, task: AuditTask, model_config: ModelConfig
) -> None:
    client = UnitClient(reject_gate=True)
    assert execute(tmp_path, task, model_config, client)["outcome"] == "REJECTED"
    assert client.roles == ["gate"]
