"""Verify a local dashboard server using installed Chrome and Playwright."""
import argparse
import io
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
from playwright.sync_api import expect, sync_playwright

DESTINATION = Path("docs/submission/figures")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--offline", action="store_true", help="Block browser requests to non-loopback hosts.")
    parser.add_argument("--no-screenshots", action="store_true")
    args = parser.parse_args()
    if not args.no_screenshots:
        DESTINATION.mkdir(parents=True, exist_ok=True)
    blocked_requests = []
    unseen = pd.read_csv("artifacts/demo.csv").iloc[:4].copy()
    unseen["IncidentId"] = [f"browser-demo-{index}" for index in range(len(unseen))]
    payload = io.BytesIO()
    unseen.to_csv(payload, index=False)
    with sync_playwright() as browser_api:
        browser = browser_api.chromium.launch(executable_path=CHROME, headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 960}, service_workers="block")
        if args.offline:
            def local_only(route):
                url = urlsplit(route.request.url)
                if url.hostname in {"127.0.0.1", "localhost", "::1"}:
                    route.continue_()
                else:
                    blocked_requests.append(url.hostname)
                    route.abort()
            page.route("**/*", local_only)
        page.goto(f"http://127.0.0.1:{args.port}", wait_until="domcontentloaded")
        expect(page.get_by_role("heading", name="SentinelAI")).to_be_visible(timeout=30_000)
        expect(page.get_by_text("Held-out GUIDE demo")).to_be_visible()
        expect(page.locator("[data-testid=stDataFrame] canvas").first).to_be_visible(timeout=30_000)
        if not args.no_screenshots:
            page.screenshot(path=DESTINATION / "dashboard_queue.png", animations="disabled")
        file_input = page.locator('input[type="file"]')
        file_input.set_input_files({"name": "unseen.csv", "mimeType": "text/csv",
                                    "buffer": payload.getvalue()})
        expect(page.get_by_text("Uploaded incidents")).to_be_visible()
        expect(page.get_by_role("tab", name="Investigation", exact=True)).to_have_count(1)
        page.get_by_role("tab", name="Investigation").click()
        expect(page.get_by_text("browser-demo-", exact=False).first).to_be_visible()
        page.get_by_role("button", name="Explain True Positive probability").click()
        expect(page.get_by_text("SHAP contributions refer to the model probability before calibration.")).to_be_visible(timeout=30_000)
        if not args.no_screenshots:
            page.screenshot(path=DESTINATION / "dashboard_investigation.png", animations="disabled")
        browser.close()
    print("Verified local browser navigation, unseen CSV upload, inference, and SHAP.")
    if args.offline:
        print(f"Non-loopback browser traffic blocked. External requests attempted: {len(blocked_requests)}.")


if __name__ == "__main__":
    main()
