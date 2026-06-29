"""
tests/conftest.py - Shared pytest fixtures.

A "fixture" is reusable setup code that pytest provides to tests.
Any test that takes `client` as an argument automatically gets the
configured test client below. This avoids repeating setup in every test.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    """
    Provides a FastAPI TestClient.

    TestClient lets us call our API endpoints directly in tests without
    running a real server or making real network calls. It's the standard
    way to write integration tests for FastAPI.
    """
    with TestClient(app) as test_client:
        yield test_client
