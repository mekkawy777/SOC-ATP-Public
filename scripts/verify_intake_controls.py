"""Verify CSV intake and queue controls against the running local services."""
import csv
from io import StringIO
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def sample_csv():
    stream = StringIO()
    writer = csv.writer(stream)
    writer.writerow(["OrgId", "IncidentId", "AlertId", "Timestamp", "Category", "EntityType",
                     "EvidenceRole", "intake_evidence", "intake_alerts", "utc_hour", "utc_weekday"])
    for index in range(15):
        writer.writerow(["QA", f"QA-{index:02}", f"QA-A{index:02}", "2025-01-06T10:00:00Z",
                         "InitialAccess", "User", "Related", index + 2, 1, 10, 0])
    return stream.getvalue().encode()


def main():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=CHROME, headless=True)
        page = browser.new_page()
        page.goto("http://127.0.0.1:3000")
        expect(page.get_by_text("API ready")).to_be_visible()
        triage = page.get_by_role("button", name="Alert triage", exact=True)
        triage.focus()
        triage.press("Enter")
        expect(page.get_by_role("heading", name="Ranked incident queue")).to_be_visible()
        upload = page.locator('input[type="file"]')
        for filename, payload in (
            ("empty.csv", b""), ("missing.csv", b"IncidentId\nQA-01\n"),
            ("malformed.csv", b'OrgId,IncidentId\n"unfinished,QA-01'),
            ("oversized.csv", b"x" * (5 * 1024 * 1024 + 1)),
        ):
            spec = {"name": filename, "mimeType": "text/csv", "buffer": payload}
            if filename != "missing.csv":
                upload.set_input_files(spec)
                expected_error = {
                    "empty.csv": "at least one incident",
                    "malformed.csv": "unclosed quote",
                    "oversized.csv": "no larger than 5 MiB",
                }[filename]
                expect(page.get_by_role("alert").filter(has_text=expected_error)).to_be_visible()
            else:
                with page.expect_response(lambda rpt: rpt.url.endswith("/api/infer/csv")) as rejected:
                    upload.set_input_files(spec)
                assert rejected.value.status == 422, (filename, rejected.value.status)
                expect(page.locator(".notice.error")).to_be_visible()
        payload = sample_csv()
        with page.expect_response(lambda response: response.url.endswith("/api/infer/csv")
                                  and response.request.method == "POST") as request:
            upload.set_input_files({"name": "valid.csv", "mimeType": "text/csv", "buffer": payload})
        assert request.value.status == 200, request.value.text()
        records = request.value.json()
        assert len(records) == 15
        expect(page.locator(".notice.error")).to_have_count(0)
        table = page.get_by_role("table")
        expect(table.get_by_role("row")).to_have_count(11)
        first = table.get_by_role("row").nth(1)
        expect(first.get_by_role("button")).to_have_text(records[0]["IncidentId"])
        expect(first.get_by_role("cell").nth(3)).to_have_text(f"{records[0]['risk_score']:.1f}")
        page.get_by_role("button", name="Next", exact=True).click()
        expect(table.get_by_role("row")).to_have_count(6)
        page.get_by_role("button", name="Previous", exact=True).click()
        expect(table.get_by_role("row")).to_have_count(11)
        page.get_by_label("Predicted grade").select_option(records[0]["prediction"])
        expected = sum(row["prediction"] == records[0]["prediction"] for row in records)
        expect(page.locator(".pagination span")).to_have_text(f"{expected} incidents")
        page.get_by_label("Predicted grade").select_option("")
        page.get_by_label("Minimum risk").fill("100")
        expect(page.get_by_text("No matching incidents.", exact=False)).to_be_visible()
        page.get_by_label("Minimum risk").fill("0")
        expect(table.get_by_role("row")).to_have_count(11)
        browser.close()
    (ROOT / "docs/qa/intake-controls.md").write_text(
        "# Intake browser verification\n\n"
        "| Control | Expected | Observed |\n|---|---|---|\n"
        "| Keyboard navigation | Enter opens Alert triage | PASS |\n"
        "| CSV upload errors | Reject empty, missing-column, malformed, and oversized files | PASS |\n"
        "| CSV recovery | Score a valid upload after errors and clear the error state | PASS, 15 results |\n"
        "| Display and API agreement | First ranked incident and rounded risk agree | PASS |\n"
        "| Next and previous | Page through 10 then five incident rows | PASS |\n"
        "| Grade filter | Display the same matching count as the API output | PASS |\n"
        "| Minimum risk | Show empty state at 100 and restore rows at zero | PASS |\n"
    )
    print("Verified keyboard navigation, four CSV error cases, scoring recovery, parity, pagination and filters.")


if __name__ == "__main__":
    main()
