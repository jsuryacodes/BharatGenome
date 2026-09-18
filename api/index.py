"""Vercel entrypoint: serves the FastAPI app as a Python function.

`vercel.json` rewrites /api/* here; the backend package lives in ../backend.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.main import app  # noqa: E402

__all__ = ["app"]
