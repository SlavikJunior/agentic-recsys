from __future__ import annotations

import hashlib
import json
import math
from typing import Any

from experiment_auditor.contracts import AuditTask, Judgment, Report, json_pointer


def verify(
    task: AuditTask, evidence: dict[str, dict[str, Any]], report: Report, judgment: Judgment
) -> list[str]:
    errors: list[str] = []
    known = set(evidence)
    if not judgment.accepted:
        errors.extend(
            judgment.issues + judgment.unsupported_claims or ["Independent judge rejected report"]
        )
    if not set(report.evidence_ids).issubset(known):
        errors.append("Unknown report citations")
    coverage = {entry.criterion_id: entry for entry in report.coverage}
    if len(coverage) != len(report.coverage) or set(coverage) != {ac.id for ac in task.criteria}:
        errors.append("Criterion coverage is incomplete, duplicated or unknown")
    for ac in task.criteria:
        entry = coverage.get(ac.id)
        if not entry or not entry.satisfied or ac.source_id not in entry.evidence_ids:
            errors.append(f"Unsatisfied criterion: {ac.id}")
            continue
        if not set(entry.evidence_ids).issubset(known):
            errors.append(f"Unknown criterion citation: {ac.id}")
        try:
            value = json_pointer(evidence[ac.source_id]["content"], ac.pointer)
            if ac.expected is not None and not equal(value, ac.expected):
                errors.append(f"Source does not meet expected criterion: {ac.id}")
        except (KeyError, IndexError, ValueError):
            errors.append(f"Invalid criterion pointer: {ac.id}")
    for claim in report.claims:
        try:
            actual = json_pointer(evidence[claim.source_id]["content"], claim.pointer)
            if not equal(actual, claim.value):
                errors.append(f"Unsupported claim: {claim.source_id}{claim.pointer}")
        except (KeyError, IndexError, ValueError):
            errors.append(f"Unresolvable claim: {claim.source_id}{claim.pointer}")
    for source in task.sources:
        if source.id not in evidence or evidence[source.id]["sha256"] != source.sha256:
            errors.append(f"Missing or changed evidence: {source.id}")
            continue
        item = evidence[source.id]
        raw = item.get("raw_text")
        if not isinstance(raw, str) or hashlib.sha256(raw.encode()).hexdigest() != source.sha256:
            errors.append(f"Evidence bytes do not match SHA256: {source.id}")
            continue
        try:
            original = json.loads(raw) if source.kind != "text" else raw
            if not equal(original, item["content"]):
                errors.append(f"Evidence content differs from source bytes: {source.id}")
        except json.JSONDecodeError:
            errors.append(f"Evidence source JSON is invalid: {source.id}")
    return errors


def equal(actual: object, expected: object) -> bool:
    # Python приравнивает True к 1 даже внутри списков и словарей; JSON-типы различаются.
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, dict) and isinstance(expected, dict):
        return (
            all(isinstance(key, str) for key in actual)
            and actual.keys() == expected.keys()
            and all(equal(value, expected[key]) for key, value in actual.items())
        )
    if isinstance(actual, list) and isinstance(expected, list):
        return len(actual) == len(expected) and all(
            equal(left, right) for left, right in zip(actual, expected, strict=True)
        )
    if isinstance(actual, float) and not math.isfinite(actual):
        return False
    return actual is None or isinstance(actual, str | int | float | bool) and actual == expected
