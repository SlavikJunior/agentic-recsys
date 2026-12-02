import hashlib
from pathlib import Path

import pytest

from experiment_auditor.contracts import AuditTask, Decision, ModelConfig, Source
from experiment_auditor.memory import Memory
from experiment_auditor.tools import ToolDenied, ToolGateway, write_artifact


def test_strict_decision_and_cross_family_guard(model_config: ModelConfig) -> None:
    with pytest.raises(ValueError):
        Decision.model_validate(
            {"choice": "proceed", "score": 1.1, "allowed": True, "reason": "bad"}
        )
    with pytest.raises(ValueError):
        Decision.model_validate(
            {"choice": "proceed", "score": 0.9, "allowed": False, "reason": "bad"}
        )
    with pytest.raises(ValueError):
        ModelConfig.model_validate(
            {**model_config.model_dump(), "judge": {"id": "qwen-other", "family": "qwen"}}
        )


def test_tools_reject_unknown_changed_large_and_symlink(tmp_path: Path, task: AuditTask) -> None:
    tools = ToolGateway(tmp_path)
    with pytest.raises(ToolDenied):
        tools.call("run_shell", task.sources[0])
    with pytest.raises(ToolDenied):
        ToolGateway(tmp_path, max_bytes=2).read(task.sources[0])
    (tmp_path / "link.json").symlink_to(tmp_path / "metrics.json")
    with pytest.raises(ToolDenied):
        tools.read(task.sources[0].model_copy(update={"path": "link.json"}))
    (tmp_path / "metrics.json").write_text("{}")
    with pytest.raises(ToolDenied, match="SHA256"):
        tools.read(task.sources[0])


def test_immutable_artifact_owner_and_content(tmp_path: Path) -> None:
    write_artifact(tmp_path, "metrics", "analysis", {"x": 1})
    write_artifact(tmp_path, "metrics", "analysis", {"x": 1})
    with pytest.raises(ToolDenied):
        write_artifact(tmp_path, "metrics", "analysis", {"x": 2})
    with pytest.raises(ToolDenied):
        write_artifact(tmp_path, "../", "analysis", {})


def test_fact_revision_expiry_and_source_invalidation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "source.md"
    source.write_text("protocol v1")
    memory = Memory(tmp_path / "memory.sqlite")
    try:
        memory.verify_fact(
            "protocol",
            source,
            {"protocol": "v1"},
            expected_sha=hashlib.sha256(source.read_bytes()).hexdigest(),
        )
        assert memory.get_fact("protocol")["revision"] == 1
        assert len(memory.search("protocol")) == 1
        source.write_text("protocol v2")
        assert memory.get_fact("protocol") is None
        assert memory.search("protocol") == []
        memory.verify_fact(
            "protocol",
            source,
            {"protocol": "v2"},
            expected_sha=hashlib.sha256(source.read_bytes()).hexdigest(),
        )
        assert memory.get_fact("protocol")["revision"] == 2
        monkeypatch.setattr("experiment_auditor.memory.time.time", lambda: 10**15)
        assert memory.get_fact("protocol") is None
    finally:
        memory.close()


def test_json_pointer_and_finite_comparison() -> None:
    result = ToolGateway.compare_runs({"a/b": [1.5]}, {"a/b": [2.5]}, "/a~1b/0")
    assert result["delta"] == 1.0
    with pytest.raises(ToolDenied):
        ToolGateway.compare_runs({"x": True}, {"x": 2}, "/x")


def test_nonregular_source_denied(tmp_path: Path) -> None:
    source = Source(id="dir", path="dir", kind="text", sha256=hashlib.sha256(b"").hexdigest())
    (tmp_path / "dir").mkdir()
    with pytest.raises(ToolDenied):
        ToolGateway(tmp_path).read(source)


def test_fact_persistence_rejects_source_changed_after_verification(tmp_path: Path) -> None:
    source = tmp_path / "metrics.json"
    source.write_text('{"ndcg":0.12}')
    verified_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    old_payload = {"ndcg": 0.12}
    source.write_text('{"ndcg":0.99}')
    memory = Memory(tmp_path / "memory.sqlite")
    try:
        with pytest.raises(ToolDenied, match="SHA256"):
            memory.verify_fact("metric", source, old_payload, expected_sha=verified_sha)
        assert memory.get_fact("metric") is None
    finally:
        memory.close()
