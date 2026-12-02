"""Render the seven C4 views and three sequence views from versioned DOT sources."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "diagrams"
EXPECTED = {
    "c4-landscape",
    "c4-context",
    "c4-container",
    "c4-component",
    "c4-code",
    "c4-dynamic",
    "c4-deployment",
    "sequence-accept",
    "sequence-reject",
    "sequence-resume",
}


def main() -> None:
    sources = {path.stem: path for path in OUT.glob("*.dot")}
    if set(sources) != EXPECTED:
        raise ValueError("Diagram source inventory differs from seven C4 and three sequence views")
    for name, source in sorted(sources.items()):
        for extension in ("svg", "png"):
            subprocess.run(
                ["dot", f"-T{extension}", str(source), "-o", str(OUT / f"{name}.{extension}")],
                check=True,
            )
    print(json.dumps({"c4_views": 7, "sequence_views": 3, "output": str(OUT)}))


if __name__ == "__main__":
    main()
