import uuid, time, io, json, zipfile
from fastapi.testclient import TestClient
from main import app


def test_repository_export_and_website():
    addr = f"{uuid.uuid4()}@example.com"
    with TestClient(
        app,
        base_url="https://testserver",
        headers={"X-Vulnex": "1", "X-Vx-Client": addr},
    ) as c:
        c.post(
            "/api/v1/auth/register",
            json={
                "name": "Reviewer",
                "email": addr,
                "password": "test-fixture-only",
                "terms": True,
            },
        ).raise_for_status()
        try:
            pid = c.post("/api/v1/projects", json={"name": "Repo"}).json()["id"]
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr("main.ts", "export const test = true")
                z.writestr("image.unknown", b"opaque")
                z.writestr(
                    "package.json", json.dumps({"dependencies": {"fixture": "^2.0.0"}})
                )
            for mode, target, filename, raw, expected in [
                (
                    "Repository",
                    "https://github.com/example/fixture",
                    "repo.zip",
                    buf.getvalue(),
                    "Partial",
                ),
                ("Website", "https://example.org", "empty.sarif", b"{}", "Failed"),
                (
                    "Website",
                    "https://example.org",
                    "review.sarif",
                    open("tests/fixtures/review.sarif", "rb").read(),
                    "Completed",
                ),
            ]:
                scope = {
                    "project_id": pid,
                    "mode": mode,
                    "target": target,
                    "authorized": True,
                }
                s = c.post(
                    "/api/v1/scans",
                    data={"metadata": json.dumps(scope)},
                    files={"file": (filename, raw)},
                )
                assert s.status_code == 202, s.text
                path = "/api/v1/scans/" + s.json()["id"]
                for _ in range(100):
                    result = c.get(path).json()
                    if result["status"] not in ("Running", "Queued"):
                        break
                    time.sleep(0.15)
                assert result["status"] == expected
                if mode == "Repository":
                    assert result["summary"]["dependencies"] == 1
                    assert (
                        c.get(path + "/findings").json()[0]["severity"]
                        == "Informational"
                    )
        finally:
            c.request("DELETE", "/api/v1/me", json={"confirm": addr})
