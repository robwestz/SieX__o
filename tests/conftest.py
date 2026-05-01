"""Test bootstrap: make graphify-5 importable without installing it."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
GRAPHIFY_ROOT = REPO_ROOT / "graphify-5"

for path in (REPO_ROOT, GRAPHIFY_ROOT):
    p = str(path)
    if p not in sys.path:
        sys.path.insert(0, p)
