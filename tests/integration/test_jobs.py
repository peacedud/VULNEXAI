import uuid, time
from pathlib import Path
import json
from fastapi.testclient import TestClient
from main import app


def test_worker():
    email = f"{uuid.uuid4()}@example.com"
    with TestClient(
        app,
        base_url="https://testserver",
        headers={"X-Vulnex": "1", "X-Vx-Client": email},
    ) as c:
        c.post(
            "/api/v1/auth/register",
            json={
                "name": "Test",
                "email": email,
                "password": "secure-user-example",
                "terms": True,
            },
        ).raise_for_status()
        try:
            pid = c.post("/api/v1/projects", json={"name": "Test"}).json()["id"]
            src = Path("tests/fixtures/review.sarif")
            meta = {
                "project_id": pid,
                "target": src.name,
                "mode": "File",
                "authorized": True,
            }
            res = c.post(
                "/api/v1/scans",
                data={"metadata": json.dumps(meta)},
                files={"file": (src.name, src.read_bytes())},
            )
            assert res.status_code == 202, res.text
            url = "/api/v1/scans/" + res.json()["id"]
            for _ in range(80):
                item = c.get(url).json()
                if item["status"] not in ("Running", "Queued"):
                    break
                time.sleep(0.2)
            events = c.get(url + "/events").text
            assert item["status"] == "Completed", events
            assert "event: done" in events and "Inventory" in events
            assert c.get("/api/v1/usage").json()["severity"] == {"Low": 1}
            f = c.get(url + "/findings").json()[0]
            assert f["state"] == "Requires Manual Verification"
            path = "/api/v1/findings/" + f["id"]
            assert c.get(path).json()["evidence"]["line"] == 1
            assert (
                c.patch(
                    path + "/review",
                    json={
                        "state": "Verified in Controlled Environment",
                        "note": "AI agrees",
                    },
                ).status_code
                == 422
            )
            assert (
                c.patch(
                    path + "/review",
                    json={
                        "state": "Under Review",
                        "note": "Checking original revision",
                    },
                ).status_code
                == 200
            )
            report = "/api/v1/reports/" + item["report_id"]
            assert c.get(report).json()["preview"]["target"] == "Redacted"
            for fmt in ["json", "pdf", "md", "csv", "sarif"]:
                result = c.post(report + "/export", json={"format": fmt})
                assert result.status_code == 200 and len(result.content) > 80
                assert b"example.py" not in result.content
                if fmt == "pdf":
                    from pypdf import PdfReader
                    import io

                    assert len(PdfReader(io.BytesIO(result.content)).pages) >= 2
                    if Path("../scratch").is_dir():
                        Path("../scratch/test.pdf").write_bytes(result.content)
        finally:
            c.request("DELETE", "/api/v1/me", json={"confirm": email})
