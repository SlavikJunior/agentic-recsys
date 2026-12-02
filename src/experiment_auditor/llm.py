from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from typing import Any, Protocol, TypeVar

from opentelemetry import trace
from pydantic import BaseModel, ValidationError

from experiment_auditor.contracts import ModelConfig, ModelSpec
from experiment_auditor.telemetry import Telemetry

T = TypeVar("T", bound=BaseModel)


class InferenceError(RuntimeError):
    pass


class ModelClient(Protocol):
    def generate(
        self,
        model: ModelSpec,
        role: str,
        system: str,
        payload: object,
        schema: type[T],
        max_tokens: int,
    ) -> T: ...


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        raise InferenceError("Model endpoint redirects are not permitted")


class OpenAIClient:
    def __init__(self, config: ModelConfig, telemetry: Telemetry) -> None:
        self.config = config
        self.telemetry = telemetry
        self.calls = 0
        self.records: list[dict[str, Any]] = []
        self.opener = urllib.request.build_opener(NoRedirect)

    def generate(
        self,
        model: ModelSpec,
        role: str,
        system: str,
        payload: object,
        schema: type[T],
        max_tokens: int,
    ) -> T:
        self.calls += 1
        start = time.perf_counter()
        generated_schema = schema.model_json_schema()
        record: dict[str, Any] = {
            "model": model.id,
            "family": model.family,
            "role": role,
            "outcome": "error",
            "prompt_tokens": None,
            "completion_tokens": None,
            "schema_sha256": hashlib.sha256(
                json.dumps(generated_schema, sort_keys=True).encode()
            ).hexdigest(),
        }
        request_body = {
            "model": model.id,
            "temperature": 0,
            "max_tokens": max_tokens,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "strict": True,
                    "schema": generated_schema,
                },
            },
        }
        request = urllib.request.Request(
            self.config.base_url.rstrip("/") + "/chat/completions",
            data=json.dumps(request_body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self.telemetry.span("llm.request", model=model.id, role=role):
                context = trace.get_current_span().get_span_context()
                record["trace_id"] = f"{context.trace_id:032x}"
                record["span_id"] = f"{context.span_id:016x}"
                with self.opener.open(request, timeout=self.config.timeout_seconds) as response:
                    raw = response.read(2_000_001)
                if len(raw) > 2_000_000:
                    raise InferenceError("Model response exceeds byte limit")
                envelope = json.loads(raw)
                record["response"] = envelope
                if not isinstance(envelope, dict):
                    raise InferenceError("Model response envelope must be an object")
                if envelope.get("model") != model.id:
                    raise InferenceError("Server returned a different or missing model ID")
                usage = envelope.get("usage", {})
                if not isinstance(usage, dict):
                    raise InferenceError("Model response usage must be an object when present")
                for name in ("prompt_tokens", "completion_tokens"):
                    value = usage.get(name)
                    if value is not None and (
                        isinstance(value, bool) or not isinstance(value, int) or value < 0
                    ):
                        raise InferenceError("Invalid server token usage")
                    record[name] = value
                choices = envelope.get("choices")
                if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
                    raise InferenceError("Model response choices must be a nonempty object array")
                message = choices[0].get("message")
                if not isinstance(message, dict) or not isinstance(message.get("content"), str):
                    raise InferenceError("Model response message content must be a JSON string")
                content = message["content"]
                result = schema.model_validate_json(content)
                record["outcome"] = "valid"
                return result
        except (
            urllib.error.URLError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
            UnicodeError,
            KeyError,
            IndexError,
            TypeError,
            ValidationError,
        ) as exc:
            raise InferenceError(f"Inference failed: {type(exc).__name__}") from exc
        finally:
            record["duration_seconds"] = time.perf_counter() - start
            self.records.append(record)
            self.telemetry.event(
                "model_call", **{key: value for key, value in record.items() if key != "response"}
            )
