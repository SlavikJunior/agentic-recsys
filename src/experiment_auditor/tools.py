from __future__ import annotations

import hashlib
import json
import os
import stat
from pathlib import Path
from typing import Any

from experiment_auditor.contracts import Source, canonical, json_pointer


class ToolDenied(ValueError):
    pass


class ToolGateway:
    """A narrow capability surface; filesystem/network isolation remains external."""

    def __init__(self, corpus_root: Path, max_bytes: int = 250_000) -> None:
        self.root = corpus_root.resolve(strict=True)
        self.max_bytes = max_bytes

    def resolve(self, relative: str) -> Path:
        path = Path(relative)
        if path.is_absolute() or ".." in path.parts:
            raise ToolDenied("Only relative paths without traversal are permitted")
        target = (self.root / path).resolve(strict=True)
        if not target.is_relative_to(self.root) or not target.is_file():
            raise ToolDenied("Source escapes the corpus or is not a regular file")
        return target

    def read(self, source: Source) -> dict[str, Any]:
        self.resolve(source.path)
        # openat + NOFOLLOW не допускает подмену каталога symlink между проверкой и чтением.
        descriptor = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            parts = Path(source.path).parts
            for part in parts[:-1]:
                child = os.open(
                    part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=descriptor
                )
                os.close(descriptor)
                descriptor = child
            file_descriptor = os.open(
                parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=descriptor
            )
            with os.fdopen(file_descriptor, "rb") as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    raise ToolDenied("Source is not a regular file")
                raw = stream.read(self.max_bytes + 1)
        except OSError as exc:
            raise ToolDenied("Source is inaccessible or contains a symlink") from exc
        finally:
            os.close(descriptor)
        if len(raw) > self.max_bytes:
            raise ToolDenied("Source exceeds byte budget")
        digest = hashlib.sha256(raw).hexdigest()
        if digest != source.sha256:
            raise ToolDenied("Source SHA256 changed or does not match the task")
        content = raw.decode("utf-8")
        parsed = json.loads(content) if source.kind in {"metrics", "protocol"} else content
        return {
            "id": source.id,
            "sha256": digest,
            "kind": source.kind,
            "content": parsed,
            "raw_text": content,
        }

    def call(self, name: str, source: Source) -> dict[str, Any]:
        allowed = {"read_source": "text", "read_metrics": "metrics", "inspect_protocol": "protocol"}
        if name not in allowed or source.kind != allowed[name]:
            raise ToolDenied("Tool is not allowlisted for this source")
        return self.read(source)

    @staticmethod
    def compare_runs(left: dict[str, Any], right: dict[str, Any], pointer: str) -> dict[str, float]:
        a, b = json_pointer(left, pointer), json_pointer(right, pointer)
        if (
            isinstance(a, bool)
            or isinstance(b, bool)
            or not isinstance(a, int | float)
            or not isinstance(b, int | float)
        ):
            raise ToolDenied("Comparison requires finite numerical metrics")
        delta = float(b) - float(a)
        canonical(delta)
        return {"left": float(a), "right": float(b), "delta": delta}


def write_artifact(root: Path, role: str, name: str, content: object) -> Path:
    if role not in {"research", "metrics", "risks", "synthesis", "judge", "verifier", "gate"}:
        raise ToolDenied("Unknown artifact owner")
    if not name.replace("-", "").replace("_", "").isalnum():
        raise ToolDenied("Invalid artifact name")
    directory = root / role
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}.json"
    raw = canonical(content).encode()
    if path.exists() and path.read_bytes() != raw:
        raise ToolDenied("Immutable artifact already exists with different content")
    path.write_bytes(raw)
    return path
