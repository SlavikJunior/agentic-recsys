from __future__ import annotations

import hashlib
import json
from pathlib import Path


def source_fingerprint() -> str:
    package = Path(__file__).parent
    files = {
        str(path.relative_to(package)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(package.glob("*.py"))
    }
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
