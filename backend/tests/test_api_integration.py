"""
tests/test_api_integration.py - Integration tests for API endpoints.

INTEGRATION TESTS: these test multiple components working together.
They use the TestClient to make real calls through the full stack:
route → service → (database where applicable).

Note: these require the database to be available. In CI, we spin up
a Postgres + Redis service for them to run against.
"""

import uuid


def test_root_endpoint(client):
    """The root endpoint should return app info."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["app"] == "MoodSync"


def test_health_endpoint(client):
    """Health check should report service statuses."""
    response = client.get("/health")
    # 200 if all healthy, 503 if degraded — both are valid responses
    assert response.status_code in (200, 503)
    data = response.json()
    assert "services" in data


def test_register_and_login_flow(client):
    """
    Full auth flow integration test:
    register a new user → then log in with those credentials.
    Touches: route + auth service + user service + database.
    """
    # Unique email each run so the test is repeatable
    unique = uuid.uuid4().hex[:8]
    email = f"test_{unique}@example.com"

    # Register
    register_resp = client.post("/api/auth/register", json={
        "email": email,
        "username": f"user_{unique}",
        "password": "TestPassword123",
    })
    assert register_resp.status_code == 201
    register_data = register_resp.json()
    assert "access_token" in register_data
    assert register_data["user"]["email"] == email
    # Password must NEVER appear in the response
    assert "hashed_password" not in register_data["user"]
    assert "password" not in register_data["user"]

    # Login with the same credentials
    login_resp = client.post("/api/auth/login", json={
        "email": email,
        "password": "TestPassword123",
    })
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()


def test_login_with_wrong_password_fails(client):
    """Wrong password must return 401 Unauthorized."""
    unique = uuid.uuid4().hex[:8]
    email = f"test_{unique}@example.com"

    client.post("/api/auth/register", json={
        "email": email,
        "username": f"user_{unique}",
        "password": "CorrectPassword123",
    })

    login_resp = client.post("/api/auth/login", json={
        "email": email,
        "password": "WrongPassword999",
    })
    assert login_resp.status_code == 401


def test_recommendations_require_auth(client):
    """
    Recommendations endpoint must reject unauthenticated requests.
    This verifies our login gate (the product decision from Day 8).
    """
    response = client.post("/api/recommendations/", json={
        "mood_text": "feeling pumped",
        "limit": 10,
    })
    # No token → should be rejected (401 or 403)
    assert response.status_code in (401, 403)


def test_songs_list_endpoint(client):
    """The songs catalog endpoint should return a paginated list."""
    response = client.get("/api/songs/?limit=5&offset=0")
    assert response.status_code == 200
    data = response.json()
    assert "songs" in data
    assert "total" in data
    assert len(data["songs"]) <= 5
