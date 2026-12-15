"""Browser acceptance for the cinematic local dashboard."""
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

WIDTHS = (1440, 1280, 1024, 768, 390)
PAGES = ("Overview", "Alert triage", "Model performance", "Active learning", "Documentation")
OUT = Path("docs/qa/cinematic")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        browser = playwright.chromium.launch(executable_path=chrome, headless=True)
        page = browser.new_page(viewport={"width":1440,"height":1050}, service_workers="block",
                                reduced_motion="reduce")
        errors, external = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def block_external(route):
            if urlsplit(route.request.url).hostname == "127.0.0.1":
                route.continue_()
            else:
                external.append(route.request.url)
                route.abort()

        page.route("**/*", block_external)
        page.goto("http://127.0.0.1:3000/")
        expect(page.get_by_text("API ready")).to_be_visible()
        expect(page.get_by_text("Awaiting intake data")).to_be_visible()
        page.screenshot(path=OUT/"overview-empty.png", animations="disabled")
        with page.expect_file_chooser():
            page.get_by_role("button",name="Upload intake CSV").click()
        page.keyboard.press("Meta+k")
        dialog = page.get_by_role("dialog",name="Command palette")
        expect(dialog).to_be_visible()
        expect(dialog.get_by_label("Search commands")).to_be_focused()
        dialog.get_by_label("Search commands").fill("not a real command")
        expect(dialog.get_by_text("No matching commands.")).to_be_visible()
        page.keyboard.press("Escape")
        expect(dialog).not_to_be_visible()
        page.get_by_role("button",name="Open command palette").click()
        dialog.get_by_label("Search commands").fill("model")
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading",name="Model performance")).to_be_visible()
        page.get_by_role("button",name="Overview",exact=True).click()
        page.get_by_role("button",name="Run sample intake").click()
        expect(page.get_by_text("3 incidents analyzed by the champion.")).to_be_visible()
        page.get_by_role("button",name="Overview",exact=True).click()
        expect(page.get_by_text("3 incidents in the latest batch")).to_be_visible()
        legend = page.locator(".mix-legend button").first
        legend.hover()
        expect(page.locator(".mix-ring small")).to_have_text("True Positive")
        legend.click()
        expect(page.get_by_label("Predicted grade")).to_have_value("TruePositive")
        page.get_by_label("Predicted grade").select_option("")
        page.get_by_role("button",name="DEMO-01").click()
        page.get_by_role("button",name="Generate SHAP explanation").click()
        expect(page.get_by_role("heading",name="Feature contributions")).to_be_visible(timeout=25000)
        for width in WIDTHS:
            page.set_viewport_size({"width":width,"height":1000})
            for theme in ("dark","light"):
                if theme=="light":
                    page.get_by_role("button",name="Light mode").click()
                for label in PAGES:
                    page.get_by_role("button",name=label,exact=True).click()
                    expect(page.get_by_role("heading",name=label,exact=True)).to_be_visible()
                    assert page.evaluate("document.documentElement.scrollWidth")<=width,(width,theme,label)
                    if width in (1440,390) or label=="Overview":
                        page.screenshot(path=OUT/f"{label.lower().replace(' ','-')}-{width}-{theme}.png",
                                        animations="disabled",full_page=True)
                if theme=="light":
                    page.get_by_role("button",name="Dark mode").click()
        assert not errors, errors
        assert not external, external
        browser.close()
    print("Cinematic QA: 50 page/theme/viewport layouts plus command palette, live charts, file chooser and SHAP passed.")


if __name__=="__main__":
    main()
