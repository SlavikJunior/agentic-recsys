from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import re
import subprocess
import sys
import tomllib
import uuid
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast

from experiment_auditor.contracts import AuditTask, ModelConfig, canonical
from experiment_auditor.evaluation import evaluate_models, verify_corpus
from experiment_auditor.harness import Harness, SandboxBackend, TaskContract, plan_task
from experiment_auditor.llm import OpenAIClient
from experiment_auditor.telemetry import Telemetry, metrics_bytes
from experiment_auditor.workflow import Auditor


def config_from(path: Path) -> ModelConfig:
    return ModelConfig.model_validate(tomllib.loads(path.read_text()))


def demo_task(project: Path, scenario: str, run_id: str) -> AuditTask:
    sources = []
    for identifier, name, kind in [
        ("metrics", "metrics.json", "metrics"),
        ("protocol", "protocol.json", "protocol"),
    ]:
        raw = (project / "evals" / name).read_bytes()
        sources.append(
            {
                "id": identifier,
                "path": name,
                "kind": kind,
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        )
    return AuditTask.model_validate(
        {
            "id": run_id,
            "question": (
                "Audit the metric and protocol. State exact NDCG@10 and whether "
                "train-only preprocessing is documented. Do not infer online uplift."
            ),
            "sources": sources,
            "criteria": [
                {
                    "id": "AC-metric",
                    "description": "NDCG@10 is exactly the measured source value",
                    "source_id": "metrics",
                    "pointer": "/ndcg_at_10",
                    "expected": 0.999 if scenario == "reject" else 0.12,
                },
                {
                    "id": "AC-protocol",
                    "description": "Preprocessing fits train only",
                    "source_id": "protocol",
                    "pointer": "/train_only",
                    "expected": True,
                },
            ],
            "budget": {"max_model_calls": 12, "max_output_tokens": 1200, "max_retries": 1},
        }
    )


def run_task(
    args: argparse.Namespace,
    task: AuditTask,
    corpus: Path,
    *,
    resume: bool = False,
    pause: bool = False,
) -> dict[str, Any]:
    config = config_from(args.config)
    with ExitStack() as cleanup:
        telemetry = Telemetry(args.artifacts / "telemetry", os.environ.get("AUDITOR_OTLP_ENDPOINT"))
        cleanup.callback(telemetry.close)
        client = OpenAIClient(config, telemetry)
        auditor = Auditor(args.project, corpus, args.artifacts, config, client, telemetry, task)
        cleanup.callback(auditor.close)
        try:
            return auditor.run(resume=resume, pause_after_research=pause)
        finally:
            (auditor.directory / f"model-calls-{uuid.uuid4().hex}.json").write_text(
                canonical(client.records)
            )


def serve_metrics(path: Path, port: int) -> None:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path != "/metrics":
                self.send_error(404)
                return
            data = metrics_bytes(path)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4")
            self.end_headers()
            self.wfile.write(data)

    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Evidence-linked recommendation experiment auditor")
    root.add_argument("--project", type=Path, default=Path.cwd())
    root.add_argument("--config", type=Path, default=Path("configs/models.toml"))
    root.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    commands = root.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("audit")
    audit.add_argument("task", type=Path)
    audit.add_argument("--corpus", type=Path, required=True)
    audit.add_argument("--resume", action="store_true")
    audit.add_argument("--pause-after-research", action="store_true")
    demo = commands.add_parser("demo")
    demo.add_argument("--scenario", choices=["accept", "reject", "resume"], required=True)
    demo.add_argument("--run-id", default=None)
    evaluate = commands.add_parser("eval-models")
    evaluate.add_argument("--suite", type=Path, default=Path("evals/model-selection.jsonl"))
    recurring = commands.add_parser("continuous-eval")
    recurring.add_argument("--suite", type=Path, default=Path("evals/model-selection.jsonl"))
    recurring.add_argument("--baseline", type=Path, required=True)
    recurring.add_argument("--output", type=Path, required=True)
    recurring.add_argument("--max-runs", type=int, default=1)
    recurring.add_argument("--interval-seconds", type=float, default=60.0)
    recurring.add_argument("--drift-threshold", type=float, default=0.05)
    corpus = commands.add_parser("verify-corpus")
    corpus.add_argument("--catalog", type=Path, required=True)
    corpus.add_argument("--min-papers", type=int, default=30)
    corpus.add_argument("--min-year", type=int, default=2025)
    evidence = commands.add_parser("verify-evidence")
    evidence.add_argument("--run-id", required=True)
    metrics = commands.add_parser("metrics")
    metrics.add_argument("--port", type=int, default=8011)
    reports = commands.add_parser("build-reports")
    reports.add_argument("--workspace", type=Path, default=Path.cwd().parent)
    reports.add_argument(
        "--experiment",
        type=Path,
        default=Path("../recsys-ecommerce/artifacts/block2/run-20261126"),
    )
    reports.add_argument("--final", action="store_true")
    reports.add_argument("--evidence-index", type=Path)
    reports.add_argument("--agent-artifacts", type=Path)
    harness_plan = commands.add_parser("plan-task", help="Validate a coding task and emit its DAG")
    harness_plan.add_argument("contract", type=Path)
    harness_run = commands.add_parser(
        "run-task", help="Execute a coding task through a sandbox adapter"
    )
    harness_run.add_argument("contract", type=Path)
    harness_run.add_argument("--project", type=Path, default=Path.cwd())
    harness_run.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    harness_run.add_argument("--resume", action="store_true")
    harness_run.add_argument(
        "--sandbox-factory",
        required=True,
        help="Trusted Python factory as module:function; it must enforce OS-level isolation",
    )
    return root


def main() -> None:
    args = parser().parse_args()
    try:
        if args.command == "metrics":
            serve_metrics(args.artifacts / "telemetry" / "events.jsonl", args.port)
            return
        if args.command == "plan-task":
            contract = TaskContract.model_validate_json(args.contract.read_text())
            result = plan_task(contract)
            print(canonical(result))
            return
        if args.command == "run-task":
            contract = TaskContract.model_validate_json(args.contract.read_text())
            module_name, separator, factory_name = args.sandbox_factory.partition(":")
            if not separator or not module_name.isidentifier() or not factory_name.isidentifier():
                raise ValueError("Sandbox factory must use the module:function form")
            factory = getattr(importlib.import_module(module_name), factory_name)
            sandbox = factory()
            harness = Harness(contract, args.project, args.artifacts, cast(SandboxBackend, sandbox))
            verdict = harness.run(resume=args.resume)
            print(canonical(verdict))
            sys.exit(0 if verdict["status"] == "accepted" else 2)
        if args.command == "build-reports":
            from experiment_auditor.reports import build_reports

            result = build_reports(
                args.project,
                args.workspace,
                args.experiment,
                final=args.final,
                evidence_index=args.evidence_index,
                agent_artifacts=args.agent_artifacts,
            )
            print(canonical(result))
            return
        if args.command == "verify-corpus":
            result = verify_corpus(args.catalog, args.min_papers, args.min_year)
            print(canonical(result))
            sys.exit(0 if result["verified"] else 2)
        if args.command == "continuous-eval":
            from experiment_auditor.continuous import recurring_evaluation

            config = config_from(args.config)
            telemetry = Telemetry(
                args.artifacts / "telemetry", os.environ.get("AUDITOR_OTLP_ENDPOINT")
            )
            try:
                result = recurring_evaluation(
                    OpenAIClient(config, telemetry),
                    config,
                    args.suite,
                    args.baseline,
                    args.output,
                    max_runs=args.max_runs,
                    interval_seconds=args.interval_seconds,
                    drift_threshold=args.drift_threshold,
                )
            finally:
                telemetry.close()
            print(canonical(result))
            sys.exit(0 if result["drift_runs"] == 0 else 2)
        if args.command == "eval-models":
            config = config_from(args.config)
            telemetry = Telemetry(
                args.artifacts / "telemetry", os.environ.get("AUDITOR_OTLP_ENDPOINT")
            )
            try:
                result = evaluate_models(OpenAIClient(config, telemetry), config, args.suite)
            finally:
                telemetry.close()
            args.artifacts.mkdir(parents=True, exist_ok=True)
            (args.artifacts / "model-evaluation.json").write_text(canonical(result))
            summaries = cast(list[dict[str, Any]], result["summaries"])
            print(canonical(summaries))
            sys.exit(0 if all(r["schema_failure_rate"] == 0 for r in summaries) else 2)
        if args.command == "verify-evidence":
            from experiment_auditor.contracts import Judgment, Report
            from experiment_auditor.verifier import verify

            if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", args.run_id):
                raise ValueError("Invalid run ID")
            directory = args.artifacts / "runs" / args.run_id
            task = AuditTask.model_validate_json((directory / "task.json").read_text())
            state = json.loads((directory / "result.json").read_text())
            errors = verify(
                task,
                state["evidence"],
                Report.model_validate(state["report"]),
                Judgment.model_validate(state["judgment"]),
            )
            print(
                canonical(
                    {
                        "verified": not errors,
                        "issues": errors,
                        "scope": (
                            "Stored snapshot integrity; live corpus revalidation "
                            "happens during audit/resume"
                        ),
                    }
                )
            )
            sys.exit(0 if not errors else 2)
        if args.command == "demo":
            run_id = args.run_id or f"demo-{args.scenario}-{uuid.uuid4().hex[:8]}"
            task = demo_task(args.project, args.scenario, run_id)
            corpus = args.project / "evals"
            if args.scenario == "resume":
                run_task(args, task, corpus, pause=True)
                result = run_task(args, task, corpus, resume=True)
            else:
                result = run_task(args, task, corpus)
            print(canonical(result))
            expected = "REJECTED" if args.scenario == "reject" else "ACCEPTED"
            sys.exit(0 if result.get("outcome") == expected else 2)
        task = AuditTask.model_validate_json(args.task.read_text())
        result = run_task(
            args, task, args.corpus, resume=args.resume, pause=args.pause_after_research
        )
        print(canonical(result))
        sys.exit(0 if result.get("outcome") == "ACCEPTED" else 2)
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(
            canonical({"outcome": "ERROR", "error_type": type(exc).__name__, "message": str(exc)}),
            file=sys.stderr,
        )
        sys.exit(2)
