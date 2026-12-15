"""Exercise protected browser controls in a disposable extracted project."""
import argparse
import os
from pathlib import Path
from time import monotonic, sleep
import subprocess

from playwright.sync_api import expect, sync_playwright

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
BASE = "http://127.0.0.1:3000"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated-root", type=Path, required=True)
    args = parser.parse_args()
    project = args.isolated_root.resolve()
    original = Path(__file__).resolve().parents[1]
    if project == original or not (project / "scripts/local_services.py").exists():
        raise SystemExit("Use a disposable, freshly extracted project.")
    for name in ("reviews.sqlite", "pool_reviews.sqlite"):
        database = project / "artifacts" / name
        if database.exists():
            raise SystemExit(f"Expected no prior reviews in the disposable project: {name}.")
    settings = os.environ | {"SOC_ATP_NO_BROWSER": "1"}

    def launch(action):
        subprocess.run([str(project / f"{action}_SOC-ATP.command")], cwd=project,
                       env=settings, check=True)

    launch("Start")
    try:
        token = (project / ".runtime/analyst-token.txt").read_text().strip()
        headers = {"Authorization": f"Bearer {token}"}
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=CHROME, headless=True)
            page = browser.new_page()
            page.on("dialog", lambda dialog: dialog.accept())
            failures = []
            page.on("pageerror", lambda error: failures.append(str(error)))
            page.goto(BASE)
            expect(page.get_by_text("API ready")).to_be_visible()
            assert page.request.get(BASE + "/api/admin/feedback").status == 401

            def unlock(credential=token):
                page.get_by_label("Administrator token").fill(credential)
                page.get_by_role("button", name="Unlock workspace").click()

            page.get_by_role("button", name="Run sample intake").click()
            page.get_by_role("button", name="DEMO-01").click()
            unlock("qa-invalid")
            expect(page.locator(".analyst .notice.error")).to_contain_text("authorization")
            unlock()
            expect(page.get_by_role("heading", name="Review DEMO-01")).to_be_visible()
            page.get_by_label("Analyst", exact=True).fill("Isolated QA")
            page.get_by_label("Corrected label").select_option("BenignPositive")
            page.get_by_label("Review status").select_option("Escalated")
            page.get_by_label("Review note").fill("Fictional incident QA.")
            page.get_by_role("button", name="Save review").click()
            expect(page.get_by_text("Review saved.", exact=True)).to_be_visible()
            expect(page.get_by_role("cell", name="Escalated")).to_be_visible()
            page.get_by_role("button", name="Lock workspace").click()
            expect(page.get_by_label("Administrator token")).to_be_visible()
            assert page.evaluate("localStorage.length === 0 && sessionStorage.length === 0")

            page.get_by_role("button", name="Active learning", exact=True).click()
            unlock()
            expect(page.get_by_role("heading", name="Model registry")).to_be_visible()
            invalid = page.request.post(BASE + "/api/admin/development/review", headers=headers,
                data={"organization": "QA", "incident": "outside-pool", "label": "TruePositive",
                      "analyst": "Isolated QA"})
            assert invalid.status == 404
            pool = page.get_by_label("Uncertain incident")
            expect(pool.locator("option").first).to_have_text(pool.locator("option").first.inner_text())
            pool.select_option("0")
            page.get_by_label("Analyst", exact=True).fill("Isolated QA")
            page.get_by_label("Corrected label").select_option("TruePositive")
            page.get_by_label("Review note").fill("Development-pool QA only.")
            page.get_by_role("button", name="Save review").click()
            expect(page.get_by_text("Review saved.", exact=True)).to_be_visible()
            page.get_by_role("button", name="Queue candidate training").click()
            expect(page.get_by_text("Administrative request accepted.")).to_be_visible()
            deadline = monotonic() + 35
            while True:
                progress = page.request.get(BASE + "/api/admin/training", headers=headers).json()
                if progress["status"] in {"complete", "failed"}:
                    break
                assert monotonic() < deadline, progress
                sleep(.3)
            assert progress["status"] == "complete", progress
            page.get_by_role("button", name="Refresh").click()
            expect(page.get_by_text("Checksum recorded", exact=False)).to_be_visible()
            if progress["eligible"]:
                promote = page.get_by_role("button", name="Promote", exact=True)
                expect(promote).to_be_enabled()
                promote.click()
                expect(page.get_by_role("button", name="Roll back active model")).to_be_enabled()
                assert page.request.get(BASE + "/api/model").json()["version"] == progress["candidate_version"]
                page.get_by_role("button", name="Roll back active model").click()
                expect(page.get_by_role("button", name="Roll back active model")).to_be_disabled()
            else:
                expect(page.get_by_role("button", name="Promote", exact=True)).to_be_disabled()
            assert page.request.get(BASE + "/api/model").json()["version"] == "initial"
            assert not failures, failures
            launch("Stop")
            launch("Start")
            persisted = page.request.get(BASE + "/api/admin/feedback", headers=headers).json()
            assert any(item["incident"] == "DEMO-01" and item["status"] == "Escalated" for item in persisted)
            registry = page.request.get(BASE + "/api/admin/registry", headers=headers).json()
            assert any(item["version"] == progress["candidate_version"] for item in registry["candidates"])
            assert registry["active"]["version"] == "initial"
            browser.close()
    finally:
        launch("Stop")
    gate = "passed; browser promotion and rollback passed" if progress["eligible"] else "did not pass; promotion stayed disabled"
    (original / "docs/qa/analyst-controls.md").write_text(
        "# Analyst controls\n\n"
        "PASS: unauthenticated API denial, invalid browser token rejection, authenticated sign-in, "
        "persistent incident review with escalation, lock without browser credential storage, "
        "development queue selection, invalid-pool denial, training request and refresh.\n\n"
        f"Candidate gate {gate}. The disposable instance returned to the original champion. "
        "The review and candidate both survived a full launcher restart. "
        "All writes used a separate extraction.\n"
    )
    print(f"Isolated analyst workflow verified. Candidate gate {gate}.")


if __name__ == "__main__":
    main()
