import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from experiment_auditor.contracts import AuditTask, Decision, Judgment, ModelConfig, Report
from experiment_auditor.llm import InferenceError, OpenAIClient
from experiment_auditor.telemetry import Telemetry, metrics_bytes
from experiment_auditor.tools import ToolGateway
from experiment_auditor.verifier import verify
from tests.conftest import UnitClient


def envelope(model: str, **changes: Any) -> dict[str, Any]:
    return {
        "model": model,
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "choice": "proceed",
                            "score": 0.9,
                            "allowed": True,
                            "reason": "Evidence audit",
                        }
                    )
                }
            }
        ],
        "usage": {"prompt_tokens": 15, "completion_tokens": 10},
        **changes,
    }


def configure(client: OpenAIClient, response: dict[str, Any]) -> MagicMock:
    mock = MagicMock()
    mock.open.return_value.__enter__.return_value.read.return_value = json.dumps(response).encode()
    client.opener = mock
    return mock


def test_real_client_schema_usage_and_metrics(tmp_path: Path, model_config: ModelConfig) -> None:
    telemetry = Telemetry(tmp_path)
    try:
        client = OpenAIClient(model_config, telemetry)
        mock = configure(client, envelope(model_config.small.id))
        result = client.generate(model_config.small, "gate", "strict", {"x": 1}, Decision, 64)
        request = mock.open.call_args.args[0]
        body = json.loads(request.data)
        branches = body["response_format"]["json_schema"]["schema"]["oneOf"]
        assert len(branches) == 3
        assert all(branch["additionalProperties"] is False for branch in branches)
        for branch in branches:
            assert branch["properties"]["allowed"]["const"] == (
                branch["properties"]["choice"]["const"] == "proceed"
            )
        assert result.allowed
        assert client.records[0]["prompt_tokens"] == 15
        metrics = metrics_bytes(tmp_path / "events.jsonl").decode()
        assert 'auditor_model_tokens_total{kind="prompt",model="unit-small"} 15.0' in metrics
        assert 'outcome="valid"' in metrics
        events = [json.loads(line) for line in telemetry.path.read_text().splitlines()]
        call = next(event for event in events if event["event"] == "model_call")
        span = next(event for event in events if event["event"] == "span")
        assert call["trace_id"] != "0" * 32 and call["span_id"] != "0" * 16
        assert call["trace_id"] == span["trace_id"] and call["span_id"] == span["span_id"]
    finally:
        telemetry.close()


def test_missing_usage_is_unknown_not_zero(tmp_path: Path, model_config: ModelConfig) -> None:
    telemetry = Telemetry(tmp_path)
    try:
        client = OpenAIClient(model_config, telemetry)
        configure(client, envelope(model_config.small.id, usage={}))
        client.generate(model_config.small, "gate", "strict", {}, Decision, 64)
        assert client.records[0]["prompt_tokens"] is None
    finally:
        telemetry.close()


def test_server_substitution_and_invalid_schema_fail_closed(
    tmp_path: Path, model_config: ModelConfig
) -> None:
    telemetry = Telemetry(tmp_path)
    try:
        client = OpenAIClient(model_config, telemetry)
        configure(client, envelope("another-model"))
        with pytest.raises(InferenceError, match="different"):
            client.generate(model_config.small, "gate", "strict", {}, Decision, 64)
        configure(
            client,
            envelope(
                model_config.small.id, choices=[{"message": {"content": '{"allowed":"yes"}'}}]
            ),
        )
        with pytest.raises(InferenceError):
            client.generate(model_config.small, "gate", "strict", {}, Decision, 64)
        assert all(row["outcome"] == "error" for row in client.records)
    finally:
        telemetry.close()


def test_verifier_binds_parsed_content_to_exact_source_bytes(
    tmp_path: Path, task: AuditTask, model_config: ModelConfig
) -> None:
    evidence = {"metrics": ToolGateway(tmp_path).read(task.sources[0])}
    report = UnitClient().generate(model_config.strong, "synthesis", "", {}, Report, 64)
    judge = Judgment(accepted=True, unsupported_claims=[], issues=[])
    assert verify(task, evidence, report, judge) == []
    evidence["metrics"]["content"]["ndcg"] = 9.0
    changed = report.model_copy(
        update={"claims": [report.claims[0].model_copy(update={"value": 9.0})]}
    )
    errors = verify(task, evidence, changed, judge)
    assert any("differs from source bytes" in error for error in errors)


@pytest.mark.parametrize(
    "override",
    [
        {"usage": None},
        {"usage": []},
        {"choices": None},
        {"choices": [None]},
        {"choices": [{"message": None}]},
        {"choices": [{"message": {"content": None}}]},
    ],
)
def test_malformed_envelope_is_inference_error(
    tmp_path: Path, model_config: ModelConfig, override: dict[str, Any]
) -> None:
    telemetry = Telemetry(tmp_path)
    try:
        client = OpenAIClient(model_config, telemetry)
        configure(client, envelope(model_config.small.id, **override))
        with pytest.raises(InferenceError):
            client.generate(model_config.small, "gate", "strict", {}, Decision, 64)
        assert client.records[0]["outcome"] == "error"
    finally:
        telemetry.close()


@pytest.mark.parametrize(
    "original,substituted",
    [
        ({"x": True}, {"x": 1}),
        ({"x": [{"active": False}]}, {"x": [{"active": 0}]}),
        ({"x": [1, 2]}, {"x": [True, 2]}),
    ],
)
def test_nested_json_boolean_number_substitution_never_binds(
    tmp_path: Path, model_config: ModelConfig, original: dict[str, Any], substituted: dict[str, Any]
) -> None:
    from hashlib import sha256

    raw = json.dumps(original)
    source = tmp_path / "nested.json"
    source.write_text(raw)
    task = AuditTask.model_validate(
        {
            "id": "nested",
            "question": "Check exact bytes",
            "sources": [
                {
                    "id": "metrics",
                    "path": "nested.json",
                    "kind": "metrics",
                    "sha256": sha256(raw.encode()).hexdigest(),
                }
            ],
            "criteria": [{"id": "ac", "description": "Cited source", "source_id": "metrics"}],
        }
    )
    evidence = {"metrics": ToolGateway(tmp_path).read(task.sources[0])}
    evidence["metrics"]["content"] = substituted
    report = UnitClient().generate(model_config.strong, "synthesis", "", {}, Report, 64)
    errors = verify(
        task, evidence, report, Judgment(accepted=True, unsupported_claims=[], issues=[])
    )
    assert any("differs from source bytes" in error for error in errors)


def test_recurring_drift_uses_same_suite_and_detects_schema_failures() -> None:
    from experiment_auditor.continuous import drift_report

    baseline = {"suite_sha256": "abc", "summaries": [{"model": "m", "accuracy": 0.8}]}
    current = {
        "suite_sha256": "abc",
        "summaries": [{"model": "m", "accuracy": 0.6, "schema_failure_rate": 0.1}],
    }
    assert len(drift_report(current, baseline, 0.05)) == 2
    with pytest.raises(ValueError, match="suites differ"):
        drift_report({**current, "suite_sha256": "other"}, baseline, 0.05)


def test_invalid_utf8_becomes_failed_evaluation_rows(
    tmp_path: Path, model_config: ModelConfig
) -> None:
    from experiment_auditor.evaluation import evaluate_models

    suite = tmp_path / "suite.jsonl"
    suite.write_text(
        json.dumps(
            {
                "id": "bad-utf8",
                "system": "Strict decision",
                "input": {},
                "expected_choice": "proceed",
            }
        )
        + "\n"
    )
    telemetry = Telemetry(tmp_path / "telemetry")
    try:
        client = OpenAIClient(model_config, telemetry)
        mock = MagicMock()
        mock.open.return_value.__enter__.return_value.read.return_value = b"\xff"
        client.opener = mock
        result = evaluate_models(client, model_config, suite)
        assert len(result["results"]) == 3
        assert all(row["raw"]["outcome"] == "error" for row in result["results"])
        assert all(row["schema_failure_rate"] == 1 for row in result["summaries"])
    finally:
        telemetry.close()
