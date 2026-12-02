from __future__ import annotations

import json
import resource
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest


class Telemetry:
    def __init__(self, directory: Path, otlp_endpoint: str | None = None) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "events.jsonl"
        self.lock = threading.Lock()
        self.provider = TracerProvider(
            resource=Resource.create({"service.name": "experiment-auditor"})
        )
        if otlp_endpoint:
            self.provider.add_span_processor(
                BatchSpanProcessor(OTLPSpanExporter(endpoint=otlp_endpoint, timeout=10))
            )
        self.tracer = self.provider.get_tracer("experiment-auditor")

    def close(self) -> None:
        self.provider.shutdown()

    @contextmanager
    def span(self, name: str, **attributes: str) -> Iterator[None]:
        start = time.perf_counter()
        with self.tracer.start_as_current_span(name, attributes=attributes) as span:
            try:
                yield
            except Exception as exc:
                self.event("span_error", name=name, error_type=type(exc).__name__)
                raise
            finally:
                context = span.get_span_context()
                self.event(
                    "span",
                    name=name,
                    duration_seconds=time.perf_counter() - start,
                    trace_id=f"{context.trace_id:032x}",
                    span_id=f"{context.span_id:016x}",
                )

    def event(self, kind: str, **data: Any) -> None:
        context = trace.get_current_span().get_span_context()
        event = {
            "timestamp": time.time(),
            "event": kind,
            "trace_id": f"{context.trace_id:032x}",
            "span_id": f"{context.span_id:016x}",
            **data,
        }
        with self.lock, self.path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")


def metrics_bytes(path: Path) -> bytes:
    registry = CollectorRegistry()
    calls = Counter(
        "auditor_model_calls",
        "Completed model requests",
        ["model", "role", "outcome"],
        registry=registry,
    )
    tokens = Counter(
        "auditor_model_tokens", "Server-reported token usage", ["model", "kind"], registry=registry
    )
    latency = Histogram(
        "auditor_model_latency_seconds", "Model request duration", ["model"], registry=registry
    )
    outcomes = Counter("auditor_task_outcomes", "Terminal tasks", ["outcome"], registry=registry)
    denied = Counter("auditor_tool_denials", "Denied tool calls", registry=registry)
    if path.is_file():
        for line in path.read_text().splitlines():
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                # Возможна единственная незавершённая append-строка живого процесса.
                continue
            if event["event"] == "model_call":
                model = event["model"]
                calls.labels(model, event["role"], event["outcome"]).inc()
                latency.labels(model).observe(event["duration_seconds"])
                for kind in ("prompt", "completion"):
                    value = event.get(f"{kind}_tokens")
                    if value is not None:
                        tokens.labels(model, kind).inc(value)
            elif event["event"] == "outcome":
                outcomes.labels(event["outcome"]).inc()
            elif event["event"] == "tool_denied":
                denied.inc()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    Gauge("auditor_process_cpu_seconds", "Exporter process CPU seconds", registry=registry).set(
        usage.ru_utime + usage.ru_stime
    )
    Gauge(
        "auditor_gpu_sampler_available",
        "GPU sampler is not implemented; zero means N/A",
        registry=registry,
    ).set(0)
    return generate_latest(registry)
