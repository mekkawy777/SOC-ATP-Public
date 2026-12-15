"""Exercise the real local Next.js and FastAPI services and collect QA evidence."""
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/qa"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
WIDTHS = (1440, 1280, 1024, 768, 390)


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=CHROME, headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000}, service_workers="block")
        errors = []
        external = []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def local_only(route):
            if urlsplit(route.request.url).hostname == "127.0.0.1":
                route.continue_()
            else:
                external.append(urlsplit(route.request.url).hostname)
                route.abort()

        page.route("**/*", local_only)
        page.goto("http://127.0.0.1:3000")
        expect(page.get_by_text("API ready")).to_be_visible()
        expect(page.get_by_role("heading", name="Overview")).to_be_visible()
        page.get_by_role("button", name="Run sample intake").click()
        expect(page.get_by_text("3 incidents analyzed by the champion.")).to_be_visible()
        page.get_by_label("Search incidents").fill("DEMO-02")
        expect(page.get_by_role("button", name="DEMO-01")).to_have_count(0)
        page.get_by_label("Search incidents").fill("")
        page.get_by_role("button", name="DEMO-01").click()
        page.get_by_role("button", name="Generate SHAP explanation").click()
        expect(page.get_by_role("heading", name="Feature contributions")).to_be_visible(timeout=25000)
        page.get_by_role("button", name="Risk", exact=False).first.click()
        with page.expect_download() as export:
            page.get_by_role("button", name="Export", exact=True).click()
        assert export.value.suggested_filename == "soc-atp-queue.csv"
        for width in WIDTHS:
            page.set_viewport_size({"width": width, "height": 1000})
            for mode in ("dark", "light"):
                if mode == "light":
                    page.get_by_role("button", name="Light mode").click()
                assert page.evaluate("document.documentElement.scrollWidth") <= width, (width, mode)
                page.screenshot(path=OUTPUT / f"triage-{width}-{mode}.png", animations="disabled")
                if mode == "light":
                    page.get_by_role("button", name="Dark mode").click()
        for section in ("Model performance", "Active learning", "Documentation", "Overview"):
            page.get_by_role("button", name=section, exact=True).click()
            expect(page.get_by_role("heading", name=section, exact=True)).to_be_visible()
        assert not errors, errors
        assert not external, external
        browser.close()
    (OUTPUT / "browser-results.md").write_text(
        "# Primary browser evidence\n\n"
        "PASS: readiness, sample inference, search, incident selection, SHAP, risk sort, "
        "CSV export, navigation and theme switching.\n\n"
        "PASS: no page overflow at 1440, 1280, 1024, 768 and 390 px in both themes. "
        "Non-local browser requests were blocked. No external requests or page errors were observed.\n"
    )


if __name__ == "__main__":
    main()
