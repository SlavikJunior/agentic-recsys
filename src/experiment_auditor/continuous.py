from __future__ import annotations

import hashlib
import json
import math
import os
import stat
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from experiment_auditor import __version__
from experiment_auditor.contracts import ModelConfig, Source, canonical
from experiment_auditor.evaluation import evaluate_models
from experiment_auditor.llm import OpenAIClient
from experiment_auditor.provenance import source_fingerprint
from experiment_auditor.tools import ToolGateway

MAX_RECORD_BYTES = 2_000_000


def bounded_bytes(path: Path) -> bytes:
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Evaluation record is not a regular file")
        raw = stream.read(MAX_RECORD_BYTES + 1)
    if len(raw) > MAX_RECORD_BYTES:
        raise ValueError("Evaluation record exceeds byte budget")
    return raw


def bounded_json(path: Path) -> Any:
    return json.loads(bounded_bytes(path))


def validate_measurement(value: object, config: ModelConfig, suite_sha: str) -> dict[str, Any]:
    if not isinstance(value, dict) or value.get("suite_sha256") != suite_sha:
        raise ValueError("Evaluation measurement has a different frozen suite")
    summaries, results = value.get("summaries"), value.get("results")
    models = {model.id: model.family for model in (config.small, config.strong, config.judge)}
    if not isinstance(summaries, list) or not isinstance(results, list) or not results:
        raise ValueError("Evaluation measurement needs summaries and raw results")
    seen: set[str] = set()
    for row in summaries:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("model"), str)
            or row["model"] not in models
        ):
            raise ValueError("Evaluation summary contains an unknown model")
        model = row["model"]
        if model in seen or row.get("family") != models[model]:
            raise ValueError("Evaluation model/family contract differs")
        seen.add(model)
        for name in ("accuracy", "schema_failure_rate"):
            metric = row.get(name)
            if (
                isinstance(metric, bool)
                or not isinstance(metric, int | float)
                or not math.isfinite(metric)
                or not 0 <= metric <= 1
            ):
                raise ValueError("Evaluation metric is invalid")
        cases = row.get("cases")
        if type(cases) is not int or cases <= 0:
            raise ValueError("Evaluation case count is invalid")
        count = sum(isinstance(result, dict) and result.get("model") == model for result in results)
        if count != cases:
            raise ValueError("Evaluation results do not match the case count")
    if seen != set(models):
        raise ValueError("Evaluation does not cover all configured models")
    for row in results:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("model"), str)
            or row["model"] not in models
            or row.get("family") != models[row["model"]]
        ):
            raise ValueError("Evaluation result model/family contract differs")
    return value


def validate_outcomes(
    value: object,
    output: Path,
    config: ModelConfig,
    suite_sha: str,
    baseline: dict[str, Any],
    threshold: float,
    maximum: int,
) -> list[dict[str, Any]]:
    if not isinstance(value, list) or len(value) > maximum:
        raise ValueError("Recurring outcome count exceeds its contract")
    gateway = ToolGateway(output, max_bytes=MAX_RECORD_BYTES)
    for position, row in enumerate(value, start=1):
        name = f"iteration-{position:04d}.json"
        if (
            not isinstance(row, dict)
            or type(row.get("iteration")) is not int
            or row["iteration"] != position
        ):
            raise ValueError("Recurring outcome order is invalid")
        if (
            row.get("artifact") != name
            or not isinstance(row.get("outcome"), str)
            or row["outcome"] not in {"STABLE", "DRIFT"}
        ):
            raise ValueError("Recurring artifact name or status is invalid")
        if not isinstance(row.get("issues"), list) or not isinstance(row.get("sha256"), str):
            raise ValueError("Recurring outcome integrity fields are invalid")
        try:
            evidence = gateway.read(
                Source(id="iteration", path=name, kind="metrics", sha256=row["sha256"])
            )
        except (OSError, ValueError) as exc:
            raise ValueError("Recurring iteration is missing or its SHA changed") from exc
        measurement = validate_measurement(evidence["content"], config, suite_sha)
        issues = drift_report(measurement, baseline, threshold)
        if row["issues"] != issues or row["outcome"] != ("DRIFT" if issues else "STABLE"):
            raise ValueError("Recurring outcome differs from its measured artifact")
    return value


def drift_report(current: dict[str, Any], baseline: dict[str, Any], threshold: float) -> list[str]:
    if not math.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("Accuracy drift threshold must be finite and in [0,1]")
    if current["suite_sha256"] != baseline["suite_sha256"]:
        raise ValueError("Baseline and current evaluation suites differ")
    reference = {row["model"]: row for row in baseline["summaries"]}
    if set(reference) != {row["model"] for row in current["summaries"]}:
        raise ValueError("Baseline and current model IDs differ")
    issues: list[str] = []
    for row in current["summaries"]:
        before = reference[row["model"]]["accuracy"]
        now = row["accuracy"]
        if not all(
            isinstance(value, int | float)
            and not isinstance(value, bool)
            and math.isfinite(value)
            and 0 <= value <= 1
            for value in (before, now)
        ):
            raise ValueError("Accuracy must be finite and in [0,1]")
        if before - now > threshold:
            issues.append(f"{row['model']}: accuracy dropped by {before - now:.6f}")
        if row["schema_failure_rate"] > 0:
            issues.append(f"{row['model']}: schema/inference failures")
    return issues


def recurring_evaluation(
    client: OpenAIClient,
    config: ModelConfig,
    suite: Path,
    baseline_path: Path,
    output: Path,
    *,
    max_runs: int = 1,
    interval_seconds: float = 60,
    drift_threshold: float = 0.05,
    sleeper: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    if type(max_runs) is not int or not 1 <= max_runs <= 100:
        raise ValueError("max_runs must be in [1,100]")
    if not math.isfinite(interval_seconds) or not 0 <= interval_seconds <= 86400:
        raise ValueError("interval_seconds must be finite and in [0,86400]")
    baseline_bytes = bounded_bytes(baseline_path)
    baseline = json.loads(baseline_bytes)
    if not isinstance(baseline, dict) or not baseline.get("results"):
        raise ValueError("Baseline must include measured raw evaluation results")
    suite_sha = hashlib.sha256(bounded_bytes(suite)).hexdigest()
    contract = {
        "auditor_version": __version__,
        "package_source_sha256": source_fingerprint(),
        "suite_sha256": suite_sha,
        "baseline_sha256": hashlib.sha256(baseline_bytes).hexdigest(),
        "models": config.model_dump(),
        "max_runs": max_runs,
        "interval_seconds": interval_seconds,
        "drift_threshold": drift_threshold,
    }
    if baseline.get("suite_sha256") != suite_sha:
        raise ValueError("Baseline does not match the frozen suite")
    baseline = validate_measurement(baseline, config, suite_sha)
    output.mkdir(parents=True, exist_ok=True)
    contract_path = output / "contract.json"
    serialized = canonical(contract)
    if contract_path.exists() and canonical(bounded_json(contract_path)) != serialized:
        raise ValueError("Recurring evaluation contract changed; choose a new output directory")
    contract_path.write_text(serialized)
    state_path = output / "outcomes.json"
    outcomes = validate_outcomes(
        bounded_json(state_path) if state_path.exists() else [],
        output,
        config,
        suite_sha,
        baseline,
        drift_threshold,
        max_runs,
    )
    for index in range(len(outcomes), max_runs):
        if hashlib.sha256(bounded_bytes(suite)).hexdigest() != suite_sha:
            raise ValueError("Evaluation suite changed during recurring run")
        measured = validate_measurement(evaluate_models(client, config, suite), config, suite_sha)
        issues = drift_report(measured, baseline, drift_threshold)
        result_path = output / f"iteration-{index + 1:04d}.json"
        record_bytes = canonical(measured).encode()
        if len(record_bytes) > MAX_RECORD_BYTES:
            raise ValueError("Evaluation artifact exceeds byte budget")
        result_path.write_bytes(record_bytes)
        outcome = {
            "iteration": index + 1,
            "timestamp": time.time(),
            "outcome": "DRIFT" if issues else "STABLE",
            "issues": issues,
            "artifact": result_path.name,
            "sha256": hashlib.sha256(record_bytes).hexdigest(),
        }
        outcomes.append(outcome)
        temporary = output / "outcomes.next.json"
        temporary.write_text(canonical(outcomes))
        temporary.replace(state_path)
        client.telemetry.event("regression", **outcome)
        if index + 1 < max_runs:
            sleeper(interval_seconds)
    return {
        "completed_runs": len(outcomes),
        "maximum_runs": max_runs,
        "drift_runs": sum(row["outcome"] == "DRIFT" for row in outcomes),
        "outcomes": outcomes,
    }
