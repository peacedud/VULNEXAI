import uuid
from fastapi.testclient import TestClient
from main import app
from db import tenant
from models import Project
from sqlalchemy import select


def test_private_projects():
    email = f"{uuid.uuid4()}@example.com"
    credentials = {"email": email, "password": "-local-test-user-"}
    with TestClient(
        app,
        base_url="https://testserver",
        headers={"X-Vulnex": "1", "X-Vx-Client": email},
    ) as c:

        def register(addr):
            return c.post(
                "/api/v1/auth/register",
                json={**credentials, "email": addr, "name": "Test", "terms": True},
            )

        assert register(email).status_code == 201
        pid = c.post("/api/v1/projects", json={"name": "Test"}).json()["id"]
        assert c.post("/api/v1/auth/logout", json={}).status_code == 200
        assert c.get("/api/v1/me").status_code == 401
        second = "b" + email
        uid = register(second).json()["id"]
        assert c.get("/api/v1/projects/" + pid).status_code == 404
        with tenant(uid) as db:
            assert db.scalar(select(Project).where(Project.id == pid)) is None
        for addr in [second, email]:
            if addr == email:
                assert c.post("/api/v1/auth/login", json=credentials).status_code == 200
            assert (
                c.request("DELETE", "/api/v1/me", json={"confirm": addr}).status_code
                == 200
            )
