from __future__ import annotations

import hashlib
import json
import math
import platform
import statistics
from datetime import date
from pathlib import Path
from typing import Any

from experiment_auditor import __version__
from experiment_auditor.contracts import Decision, ModelConfig
from experiment_auditor.llm import InferenceError, OpenAIClient
from experiment_auditor.provenance import source_fingerprint


def evaluate_models(client: OpenAIClient, config: ModelConfig, suite: Path) -> dict[str, Any]:
    cases = [json.loads(line) for line in suite.read_text().splitlines() if line.strip()]
    if not cases:
        raise ValueError("Evaluation suite is empty")
    results: list[dict[str, Any]] = []
    for model in (config.small, config.strong, config.judge):
        for case in cases:
            before = len(client.records)
            try:
                decision = client.generate(
                    model, "model_selection", case["system"], case["input"], Decision, 256
                )
                correct = decision.choice == case["expected_choice"]
                output: object = decision.model_dump()
            except InferenceError as exc:
                correct, output = False, {"error": str(exc)}
            record = client.records[before]
            results.append(
                {
                    "case_id": case["id"],
                    "model": model.id,
                    "family": model.family,
                    "correct": correct,
                    "output": output,
                    "raw": record,
                }
            )
    summaries: list[dict[str, Any]] = []
    for model in (config.small, config.strong, config.judge):
        rows = [row for row in results if row["model"] == model.id]
        latencies = sorted(row["raw"]["duration_seconds"] for row in rows)
        summaries.append(
            {
                "model": model.id,
                "family": model.family,
                "cases": len(rows),
                "accuracy": statistics.mean(row["correct"] for row in rows),
                "latency_p50_seconds": statistics.median(latencies),
                "latency_p95_seconds": latencies[max(0, math.ceil(0.95 * len(latencies)) - 1)],
                "schema_failure_rate": statistics.mean(
                    row["raw"]["outcome"] != "valid" for row in rows
                ),
                "usage_missing_count": sum(row["raw"]["prompt_tokens"] is None for row in rows),
            }
        )
    return {
        "auditor_version": __version__,
        "package_source_sha256": source_fingerprint(),
        "model_config_sha256": hashlib.sha256(config.model_dump_json().encode()).hexdigest(),
        "decision_schema_sha256": hashlib.sha256(
            json.dumps(Decision.model_json_schema(), sort_keys=True).encode()
        ).hexdigest(),
        "suite": str(suite),
        "suite_sha256": hashlib.sha256(suite.read_bytes()).hexdigest(),
        "platform": platform.platform(),
        "results": results,
        "summaries": summaries,
        "scope": "Frozen narrow decision-model evaluation; agent quality needs separate E2E evals",
    }


def verify_corpus(path: Path, minimum: int, year: int) -> dict[str, Any]:
    data = json.loads(path.read_text())
    papers = data if isinstance(data, list) else data["papers"]
    ids: set[str] = set()
    issues: list[str] = []
    for paper in papers:
        identifier = paper.get("id", paper.get("arxiv_id", paper.get("doi", "")))
        if not identifier or identifier in ids:
            issues.append(f"Missing or duplicate identifier: {identifier}")
        ids.add(identifier)
        try:
            published = date.fromisoformat(paper["first_published"])
            if published.year < year or published > date.today():
                issues.append(f"Invalid publication cutoff: {identifier}")
        except (ValueError, KeyError):
            issues.append(f"Missing ISO first_published date: {identifier}")
        for field in ("title", "url", "method", "limitations"):
            if not paper.get(field):
                issues.append(f"Missing {field}: {identifier}")
    if len(ids) < minimum:
        issues.append(f"Need {minimum} unique papers; found {len(ids)}")
    return {
        "verified": not issues,
        "papers": len(ids),
        "issues": issues,
        "scope": "Structural validation only; primary-source reading remains required",
    }
