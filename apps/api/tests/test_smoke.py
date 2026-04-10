from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.main import app


def test_smoke_flow() -> None:
    with TestClient(app) as client:
        email = f"demo-{uuid.uuid4().hex[:8]}@example.com"
        register = client.post(
            "/api/v1/auth/register",
            json={"email": email, "full_name": "Demo User", "password": "password123"},
        )
        assert register.status_code == 201

        access = register.json()["access_token"]
        headers = {"Authorization": f"Bearer {access}"}

        health = client.get("/health")
        assert health.status_code == 200

        search = client.get("/api/v1/jobs/search")
        assert search.status_code == 200
        assert len(search.json()["items"]) >= 1

        profile = client.get("/api/v1/profile", headers=headers)
        assert profile.status_code == 200

