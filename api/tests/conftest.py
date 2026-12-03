# api/tests/conftest.py
"""
Shared test setup. Tests never touch the network, the database or Gemini:
the LLM client, the DB session and the auth dependency are all replaced.
"""

import json
import os
from pathlib import Path

import pytest

# Must be set before any app module is imported: the engine and LLM client
# are created at import time. load_dotenv() never overrides these.
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost:5432/test")
os.environ.setdefault("GEMINI_API_KEY", "test-key")

BENCH_DATA = Path(__file__).resolve().parents[1] / "benchmark" / "data"


@pytest.fixture
def sample_pdf() -> bytes:
    return (BENCH_DATA / "resume_01.pdf").read_bytes()


@pytest.fixture
def sample_truth() -> dict:
    return json.loads((BENCH_DATA / "resume_01.json").read_text())


@pytest.fixture
def all_samples():
    manifest = json.loads((BENCH_DATA / "manifest.json").read_text())
    return [(m, (BENCH_DATA / f"{m['id']}.pdf").read_bytes(),
             json.loads((BENCH_DATA / f"{m['id']}.json").read_text())) for m in manifest]
