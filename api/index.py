"""Vercel FastAPI entrypoint.

Re-exports the existing app from backend/main.py so every request
(including GET / and POST /analyze) is handled by FastAPI.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"

for path in (str(ROOT), str(BACKEND)):
    if path not in sys.path:
        sys.path.insert(0, path)

from main import app  # noqa: E402  (backend/main.py)

__all__ = ["app"]
