"""Run from the repository root against the local stack."""

from playwright.sync_api import sync_playwright
import uuid, os
from pathlib import Path

base = os.getenv("E2E_BASE", "http://localhost:3000")
email = str(uuid.uuid4()) + "@example.com"


def capture(page, name):
    if Path("../scratch").is_dir():
        page.screenshot(path="../scratch/" + name + ".png", full_page=True)


with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium"),
        args=["--no-sandbox"],
    )
    page = browser.new_page(
        viewport={"width": 1320, "height": 900}, accept_downloads=True
    )
    page.set_default_timeout(18000)
    page.on("pageerror", lambda error: print(str(error)[:200]))
    page.on("response", lambda r: print(r.status, r.url) if r.status >= 400 else None)
    page.goto(base)
    page.get_by_role("link", name="File upload").click()
    page.get_by_role("link", name="Create account").click()
    page.get_by_label("Full name").fill("Test Reviewer")
    page.get_by_label("Email address").fill(email)
    page.get_by_label("Password").fill("e2e-" + str(uuid.uuid4()))
    page.get_by_role("checkbox").check()
    page.get_by_role("button", name="Create account").click()
    try:
        page.get_by_label("Project name").fill("Document review")
        page.get_by_label("Upload file").set_input_files("tests/fixtures/review.sarif")
        page.get_by_text("I am authorized", exact=False).click()
        capture(page, "new")
        page.get_by_role("button", name="Start analysis").click()
        page.get_by_role("link", name="View report").wait_for()
        capture(page, "scan")
        page.get_by_role("link", name="Documentation review").click()
        page.get_by_label("Review status").select_option(label="Under Review")
        page.get_by_label("Review note").fill(
            "Documentation checked against the release."
        )
        page.get_by_role("button", name="Save review").click()
        page.get_by_text("Documentation checked against the release.").wait_for()
        page.wait_for_timeout(500)
        capture(page, "finding")
        page.get_by_role("link", name="Reports", exact=True).click()
        page.get_by_role("link", name="review.sarif").click()
        page.get_by_label("I reviewed this report").check()
        page.get_by_role("button", name="Save report").click()
        page.get_by_text("Report saved.").wait_for()
        with page.expect_download() as result:
            page.get_by_role("button", name="PDF").click()
        assert result.value.path().read_bytes().startswith(b"%PDF")
        page.get_by_role("link", name="Dashboard").click()
        page.get_by_role("link", name="View history", exact=False).wait_for()
        page.wait_for_timeout(400)
        capture(page, "dashboard")
        page.set_viewport_size({"width": 390, "height": 844})
        capture(page, "dashboard-mobile")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.get_by_role("button", name="Workspace menu").click()
        page.get_by_role("link", name="Settings").click()
        page.get_by_text("Delete workspace account").click()
        page.get_by_label("Type your email").fill(email)
        page.get_by_role("button", name="Delete account and data").click()
        page.wait_for_url(base + "/")
        print("Browser workflow passed")
    except Exception:
        capture(page, "problem")
        print(page.locator("body").inner_text()[:1500])
        page.request.delete(
            base + "/api/v1/me", headers={"X-Vulnex": "1"}, data={"confirm": email}
        )
        raise
    finally:
        browser.close()
