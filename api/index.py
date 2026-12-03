"""
Vercel Python Serverless Function entrypoint for AccessPulse FastAPI backend.
Exposes the existing FastAPI `app` instance without changing any /api/* routes.
"""
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")

if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.main import app  # noqa: E402, F401
