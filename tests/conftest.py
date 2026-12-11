"""Shared fixtures. The organisation is simulated once per session."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.engine import CareerEngine          # noqa: E402
from backend.generator import generate           # noqa: E402

AIGERIM = "EMP-P01"        # senior personal banker -> branch manager (the brief)
TIMUR = "EMP-P02"          # data analyst -> data scientist
MADINA = "EMP-P03"         # operations specialist -> team lead
YERLAN = "EMP-P04"         # senior engineer -> engineering manager


@pytest.fixture(scope="session")
def org():
    return generate(seed=20261121, headcount=260, years=5)


@pytest.fixture(scope="session")
def engine(org):
    return CareerEngine(org)


@pytest.fixture()
def fresh_engine(org):
    """An engine whose state can be mutated without affecting other tests."""
    return CareerEngine(org)


@pytest.fixture(scope="session")
def client(engine):
    from fastapi.testclient import TestClient
    from backend import app as app_module

    app_module.state.engine = engine
    with TestClient(app_module.app) as test_client:
        app_module.state.engine = engine
        yield test_client
