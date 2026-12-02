import copy
import hashlib
import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from experiment_auditor.continuous import recurring_evaluation
from experiment_auditor.contracts import ModelConfig


def setup_run(
    tmp_path: Path, model_config: ModelConfig, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Path, MagicMock]:
    suite = tmp_path / "suite.jsonl"
    suite.write_text('{"unit":true}\n')
    models = (model_config.small, model_config.strong, model_config.judge)
    measured = {
        "suite_sha256": hashlib.sha256(suite.read_bytes()).hexdigest(),
        "results": [
            {"model": model.id, "family": model.family, "raw": "unit_only"} for model in models
        ],
        "summaries": [
            {
                "model": model.id,
                "family": model.family,
                "accuracy": 1.0,
                "schema_failure_rate": 0.0,
                "cases": 1,
            }
            for model in models
        ],
    }
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps(measured))
    evaluator = MagicMock(side_effect=lambda *_args: copy.deepcopy(measured))
    monkeypatch.setattr("experiment_auditor.continuous.evaluate_models", evaluator)
    return suite, baseline, evaluator


def test_bounded_recurring_resume_and_frozen_contract(
    tmp_path: Path, model_config: ModelConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    suite, baseline, evaluator = setup_run(tmp_path, model_config, monkeypatch)
    client = MagicMock()
    sleep = MagicMock()
    result = recurring_evaluation(
        client,
        model_config,
        suite,
        baseline,
        tmp_path / "out",
        max_runs=2,
        interval_seconds=1,
        sleeper=sleep,
    )
    assert result["completed_runs"] == 2 and evaluator.call_count == 2
    sleep.assert_called_once_with(1)
    assert (tmp_path / "out/iteration-0002.json").is_file()
    recurring_evaluation(
        client,
        model_config,
        suite,
        baseline,
        tmp_path / "out",
        max_runs=2,
        interval_seconds=1,
        sleeper=sleep,
    )
    assert evaluator.call_count == 2
    suite.write_text("changed")
    with pytest.raises(ValueError, match="frozen suite"):
        recurring_evaluation(client, model_config, suite, baseline, tmp_path / "out")


@pytest.mark.parametrize(
    "corruption",
    [
        "tampered",
        "missing",
        "reordered",
        "pathescape",
        "wrong_suite",
        "wrong_model",
        "count",
        "status",
    ],
)
def test_resume_revalidates_all_artifacts_and_outcomes(
    tmp_path: Path, model_config: ModelConfig, monkeypatch: pytest.MonkeyPatch, corruption: str
) -> None:
    suite, baseline, evaluator = setup_run(tmp_path, model_config, monkeypatch)
    output = tmp_path / "out"
    recurring_evaluation(
        MagicMock(),
        model_config,
        suite,
        baseline,
        output,
        max_runs=2,
        interval_seconds=0,
        sleeper=MagicMock(),
    )
    state = json.loads((output / "outcomes.json").read_text())
    path = output / "iteration-0001.json"
    if corruption == "tampered":
        path.write_text("tampered measurement")
    elif corruption == "missing":
        path.unlink()
    elif corruption == "reordered":
        state.reverse()
    elif corruption == "pathescape":
        state[0]["artifact"] = "../iteration-0001.json"
    elif corruption == "count":
        state.append(state[0])
    elif corruption == "status":
        state[0]["outcome"] = "SUCCESS"
    else:
        measured = json.loads(path.read_text())
        if corruption == "wrong_suite":
            measured["suite_sha256"] = "not-the-suite"
        else:
            measured["summaries"][0]["model"] = "substituted-model"
        path.write_text(json.dumps(measured))
        state[0]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    (output / "outcomes.json").write_text(json.dumps(state))
    with pytest.raises(ValueError):
        recurring_evaluation(
            MagicMock(),
            model_config,
            suite,
            baseline,
            output,
            max_runs=2,
            interval_seconds=0,
            sleeper=MagicMock(),
        )
    assert evaluator.call_count == 2
