"""Shared account setup and CSRF behavior for authenticated API tests."""
from fastapi.testclient import TestClient
import pytest


@pytest.fixture(autouse=True)
def csrf_test_client(monkeypatch):
    original = TestClient.request

    def request(client, method, url, **kwargs):
        if method.upper() not in {"GET", "HEAD", "OPTIONS"}:
            csrf = client.cookies.get("adople_csrf")
            if csrf:
                headers = dict(kwargs.get("headers") or {})
                headers.setdefault("X-CSRF-Token", csrf)
                kwargs["headers"] = headers
        return original(client, method, url, **kwargs)

    monkeypatch.setattr(TestClient, "request", request)


def register(client, email="owner@example.org"):
    response = client.post(
        "/api/auth/register", json={"email": email, "password": "StrongPass12345"}
    )
    assert response.status_code == 201, response.text
    return response.json()