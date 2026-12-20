"""Verify a single bulk CSV upload against the real Next.js and FastAPI services."""
import argparse
import csv
from io import StringIO
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


KEY = ("OrgId", "IncidentId", "AlertId")


def ids(row):
    return tuple(row[column] for column in KEY)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="A 20,000-incident evaluation CSV")
    parser.add_argument("--browser", default="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    args = parser.parse_args()
    with args.csv.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        fields, records = reader.fieldnames, list(reader)
    assert len(records) == 20_000
    expected_ids = {ids(row) for row in records}
    assert len(expected_ids) == len(records)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.browser)
        page = browser.new_page()
        page.goto("http://127.0.0.1:3000")
        expect(page.get_by_text("API ready")).to_be_visible()
        page.get_by_role("button", name="Alert triage", exact=True).click()
        upload = page.locator('input[type="file"]')
        results = []
        calls = []

        def collect(response):
            if response.url.endswith("/api/infer/csv") and response.request.method == "POST":
                body = response.request.post_data_buffer
                assert len(body) <= 1024 * 1024
                count = len(list(csv.DictReader(StringIO(body.decode()))))
                assert 1 <= count <= 500
                calls.append((response.status, count))
                if response.ok:
                    result = response.json()
                    assert len(result) == count
                    results.extend(result)

        page.on("response", collect)
        upload.set_input_files(args.csv)
        expect(page.get_by_text("20000 incidents analyzed by the champion.")).to_be_visible(timeout=150_000)
        assert len([call for call in calls if call == (200, 500)]) == 40, calls
        assert len(results) == len(records) and {ids(row) for row in results} == expected_ids
        ranked = sorted(results, key=lambda row: (-row["risk_score"], row["Timestamp"], *ids(row)[:2]))
        expect(page.locator(".pagination span")).to_have_text("20000 incidents")
        first = page.get_by_role("table").get_by_role("row").nth(1).get_by_role("button")
        expect(first).to_have_text(ranked[0]["IncidentId"])
        page.get_by_role("button", name="Next", exact=True).click()
        expect(first).to_have_text(ranked[10]["IncidentId"])
        page.get_by_role("button", name="Previous", exact=True).click()
        page.get_by_role("button", name="Risk ↓").click()
        expect(page.get_by_role("table").get_by_role("row").nth(1).get_by_role("cell").nth(3)).to_have_text(
            f'{ranked[-1]["risk_score"]:.1f}'
        )
        page.get_by_role("button", name="Risk ↑").click()
        with page.expect_download() as export:
            page.get_by_role("button", name="Export", exact=True).click()
        with export.value.path().open(newline="") as output:
            exported = list(csv.DictReader(output))
        assert [ids(row) for row in exported] == [ids(row) for row in ranked]
        assert [float(row["risk_score"]) for row in exported] == [row["risk_score"] for row in ranked]

        page.get_by_role("button", name="Overview", exact=True).click()
        bins = page.locator(".risk-plot").get_attribute("aria-label")
        assert sum(int(entry.split(": ")[1]) for entry in bins.split("; ")) == len(records)
        page.get_by_role("button", name="Alert triage", exact=True).click()

        invalid = StringIO(newline="")
        writer = csv.DictWriter(invalid, fieldnames=fields)
        writer.writeheader()
        writer.writerows([*records[:500], records[0]])
        upload.set_input_files({"name": "duplicate.csv", "mimeType": "text/csv", "buffer": invalid.getvalue().encode()})
        expect(page.locator(".notice.error")).to_contain_text("duplicate organization and incident pair", timeout=90_000)
        expect(page.locator(".pagination span")).to_have_text("20000 incidents")
        browser.close()
    print("PASS: 20,000 real incidents in 40 successful requests, exact ranked export, pagination, sorting and atomic failure.")


if __name__ == "__main__":
    main()
