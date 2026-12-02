"""Create local source/evidence delivery bundles without models, keys or machine state."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tarfile
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PROJECT = Path(__file__).resolve().parents[1]
WORKSPACE = PROJECT.parent
EXCLUDED_DIRS = {
    ".git",
    ".venv",
    ".agents",
    ".codex",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "models",
    "vm",
    "bin",
    "logs",
    "data",
    "dist",
    "artifacts",
    "evidence",
    "screenshots",
}
SOURCE_SUFFIXES = {
    ".lua",
    ".py",
    ".sh",
    ".swift",
    ".toml",
    ".ini",
    ".yaml",
    ".yml",
    ".json",
    ".md",
    ".tex",
    ".dot",
    ".svg",
    ".png",
}
SECRET_NAMES = {"auth.json", "id_ed25519", "id_rsa", "known_hosts", "user-data", "seed.iso"}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def permitted_source(path: Path, root: Path) -> bool:
    relative = path.relative_to(root)
    if path.is_symlink() or not path.is_file():
        return False
    if EXCLUDED_DIRS.intersection(relative.parts) or any(
        part.startswith("artifacts-") for part in relative.parts
    ):
        return False
    if path.name in SECRET_NAMES or path.name.startswith((".env", "._", "id_", "known_hosts")):
        return False
    if path.suffix in {".pem", ".key", ".gguf", ".pt", ".img", ".qcow2", ".iso"}:
        return False
    return path.suffix in SOURCE_SUFFIXES or path.name in {
        "uv.lock",
        "requirements-vm.txt",
        "Makefile",
        "LICENSE",
        ".gitignore",
    }


def write_archive(output: Path, paths: list[Path], root: Path) -> dict[str, Any]:
    manifest: dict[str, Any] = {}
    temporary = output.with_name(output.name + ".next")
    with tarfile.open(temporary, "w:gz") as bundle:
        for path in sorted(set(paths)):
            if path.is_symlink() or not path.is_file():
                raise ValueError("Archive inputs must be regular files without symlinks")
            relative = str(path.relative_to(root))
            manifest[relative] = {"sha256": sha256(path), "bytes": path.stat().st_size}
            bundle.add(path, arcname=relative, recursive=False)
    temporary.replace(output)
    with tarfile.open(output, "r:gz") as bundle:
        for member in bundle.getmembers():
            if not member.isfile() or member.name not in manifest:
                raise ValueError("Archive inventory contains an unexpected entry")
            stream = bundle.extractfile(member)
            if stream is None:
                raise ValueError("Archive entry is unreadable")
            with stream:
                actual = hashlib.file_digest(stream, "sha256").hexdigest()
            if actual != manifest[member.name]["sha256"]:
                raise ValueError("Archive input changed while packaging; retry on stable inputs")
    return {"path": output.name, "sha256": sha256(output), "files": manifest}


def collect_evidence() -> list[Path]:
    inputs: list[Path] = []
    recsys = WORKSPACE / "recsys-ecommerce/artifacts/block2/run-20261126"
    for pattern in ("*.json", "*.prom", "predictions_*.npz", "selection.npz"):
        inputs.extend(recsys.glob(pattern))
    for directory in (
        "block2-runtime/evidence",
        "block2-runtime/artifacts",
        "block2-runtime/artifacts-v1",
        "block2-runtime/artifacts-v2-dev",
        "block2-runtime/artifacts-v022",
        "block2-observability/evidence",
        "block2-observability/screenshots",
        "agentic-recsys/artifacts/harness-demo-v15/tasks",
        "agentic-recsys/artifacts/harness-demo-v9/tasks",
        "agentic-recsys/artifacts/harness-reject-v5/tasks",
        "agentic-recsys/artifacts/harness-smoke/tasks",
    ):
        root = WORKSPACE / directory
        if root.is_dir():
            inputs.extend(
                path
                for path in root.rglob("*")
                if path.suffix
                in {
                    ".json",
                    ".jsonl",
                    ".png",
                    ".prom",
                    ".md",
                }
                and not path.is_symlink()
                and path.is_file()
                and path.stat().st_size <= 25_000_000
            )
    inputs.extend((PROJECT / "artifacts/releases").glob("*.json"))
    return inputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--final", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--evidence-index", type=Path, default=PROJECT / "docs/evidence-index.json")
    args = parser.parse_args()
    mode = "final" if args.final else "draft"
    destination = args.output or PROJECT / "artifacts/delivery" / mode
    destination.mkdir(parents=True, exist_ok=True)
    version = tomllib.loads((PROJECT / "pyproject.toml").read_text())["project"]["version"]
    release = json.loads((PROJECT / f"artifacts/releases/auditor-{version}.json").read_text())
    wheel = PROJECT / release["wheel"]
    if sha256(wheel) != release["wheel_sha256"]:
        raise ValueError("Frozen runtime wheel differs from the reviewed release")
    report_root = PROJECT / "artifacts/reports" / mode
    report_manifest_path = report_root / "build-manifest.json"
    report_manifest = json.loads(report_manifest_path.read_text())
    if args.final:
        from experiment_auditor.reports import validate_index

        validate_index(json.loads(args.evidence_index.read_text()), WORKSPACE)
        shutil.copy2(args.evidence_index, destination / "evidence-index.json")
    if report_manifest["mode"] != mode:
        raise ValueError("PDF build mode does not match delivery mode")
    for name in ("block2-agent.pdf", "block2-recsys.pdf"):
        if sha256(report_root / name) != report_manifest["pdfs"][name]:
            raise ValueError("PDF differs from its build manifest")
        shutil.copy2(report_root / name, destination / name)
    referenced_archive = report_root / "experiment-auditor-source.tar.gz"
    if sha256(referenced_archive) != report_manifest["source_archive_sha256"]:
        raise ValueError("PDF-referenced source archive differs from its build manifest")
    shutil.copy2(referenced_archive, destination / referenced_archive.name)
    sources = {}
    for component in ("agentic-recsys", "block2-runtime", "block2-observability"):
        root = WORKSPACE / component
        paths = [path for path in root.rglob("*") if permitted_source(path, root)]
        if not paths:
            raise ValueError(f"Source component is empty: {component}")
        sources[component] = write_archive(
            destination / f"{component}-source.tar.gz", paths, WORKSPACE
        )
    evidence = write_archive(destination / "block2-evidence.tar.gz", collect_evidence(), WORKSPACE)
    shutil.copy2(wheel, destination / wheel.name)
    shutil.copy2(report_manifest_path, destination / "pdf-build-manifest.json")
    manifest = {
        "created_at": datetime.now(UTC).isoformat(),
        "mode": mode,
        "runtime_release": release,
        "pdf_referenced_source_archive": {
            "path": referenced_archive.name,
            "sha256": sha256(referenced_archive),
        },
        "sources": sources,
        "evidence": evidence,
        "publication": {
            "recsys": "https://github.com/SlavikJunior/recsys-ecommerce",
            "auditor_runtime_observability": "local_only_not_published",
        },
        "excluded": [
            "private keys",
            "credentials",
            "model weights",
            "VM images/state",
            ".venv",
            ".git",
            "runtime data/log directories",
        ],
    }
    status = (
        "Пакет прошёл финальную сборку; публикация sibling компонентов отдельно не выполнена."
        if args.final
        else (
            "ЧЕРНОВИК: полный блок ещё не принят; "
            "runtime/monitoring/index gates остаются открытыми."
        )
    )
    readme = "# Блок 2: пакет для проверки\n\n" + status + "\n\n"
    readme += (PROJECT / "docs/delivery-readme.md").read_text()
    (destination / "README.md").write_text(readme)
    names = [
        "block2-agent.pdf",
        "block2-recsys.pdf",
        "block2-evidence.tar.gz",
        "pdf-build-manifest.json",
        referenced_archive.name,
        "README.md",
        wheel.name,
        *(f"{name}-source.tar.gz" for name in sources),
    ]
    if args.final:
        names.append("evidence-index.json")
    manifest["files"] = {name: sha256(destination / name) for name in names}
    (destination / "delivery-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    )
    (destination / "SHA256SUMS").write_text(
        "".join(
            f"{sha256(destination / name)}  {name}\n" for name in [*names, "delivery-manifest.json"]
        )
    )
    print(
        json.dumps(
            {
                "output": str(destination),
                "mode": mode,
                "source_files": {key: len(value["files"]) for key, value in sources.items()},
                "evidence_files": len(evidence["files"]),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
