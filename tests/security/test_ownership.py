"""Access controls across a completed scan and its associated private records."""

import json, time, uuid
from pathlib import Path
from fastapi.testclient import TestClient
from main import app


def test_private_evidence_and_exports():
    headers = {"X-Vulnex": "1", "X-Vx-Client": str(uuid.uuid4())}
    with TestClient(app, base_url="https://testserver", headers=headers) as client:
        users = []

        def register():
            email = str(uuid.uuid4()) + "@example.com"
            credentials = {"email": email, "password": "only-for-fixtures"}
            client.post(
                "/api/v1/auth/register",
                json={**credentials, "terms": True, "name": "Fixture"},
            ).raise_for_status()
            users.append(credentials)

        try:
            register()
            project = client.post(
                "/api/v1/projects", json={"name": "Security review"}
            ).json()
            meta = {
                "mode": "Website",
                "target": "https://example.org",
                "project_id": project["id"],
                "authorized": True,
            }
            scan = client.post(
                "/api/v1/scans",
                data={"metadata": json.dumps(meta)},
                files={
                    "file": (
                        "review.sarif",
                        Path("tests/fixtures/review.sarif").read_bytes(),
                    )
                },
            ).json()
            path = "/api/v1/scans/" + scan["id"]
            for _ in range(120):
                result = client.get(path).json()
                if result["status"] not in ("Queued", "Running"):
                    break
                time.sleep(0.2)
            assert result["status"] == "Completed"
            fid = client.get(path + "/findings").json()[0]["id"]
            f = "/api/v1/findings/" + fid
            r = "/api/v1/reports/" + result["report_id"]
            draft = {
                "researcher": "Reviewer",
                "description": "",
                "reviewed": True,
                "findings": [fid],
            }
            assert client.patch(r, json=draft).json()["reviewed"]
            decision = {
                "state": "Under Review",
                "note": "Compare against the original report.",
            }
            client.patch(f + "/review", json=decision).raise_for_status()
            assert not client.get(r).json()["reviewed"]
            register()
            for url in [
                path,
                path + "/findings",
                path + "/events",
                f,
                f + "/evidence",
                r,
            ]:
                assert client.get(url).status_code == 404, url
            assert client.post(path + "/cancel", json={}).status_code == 404
            assert (
                client.post(r + "/export", json={"format": "json"}).status_code == 404
            )
            assert client.patch(f + "/review", json=decision).status_code == 404
            assert client.patch(r, json=draft).status_code == 404
            assert client.get("/api/v1/usage").json()["severity"] == {}
        finally:
            for credentials in users:
                client.post("/api/v1/auth/login", json=credentials).raise_for_status()
                client.request(
                    "DELETE", "/api/v1/me", json={"confirm": credentials["email"]}
                ).raise_for_status()
