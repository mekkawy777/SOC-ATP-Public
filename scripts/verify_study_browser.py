"""Exercise every research panel and check CSV parity against the deployed fitted pipeline."""
import json
from pathlib import Path
import shutil
from urllib.parse import urlsplit

import joblib
import numpy as np
import pandas as pd
from playwright.sync_api import sync_playwright, expect

from sentinelai.inference import read_intake, score, REQUIRED
from sentinelai.data import FEATURES, CLASSES

URL = "http://127.0.0.1:3000/"
OUTPUT = Path("docs/qa/study")
WIDTHS = (1440, 1280, 1024, 768, 390)
PANELS = ["Benchmark", "Review policy", "Independent study", "Drift & robustness", "SHAP", "Learning curves"]


def test_intake(page):
    schema = page.request.get(URL+"api/schema").json()
    assert schema["required_csv_columns"] == REQUIRED and schema["model_features"] == FEATURES
    assert schema["request_rows"] == 500 and schema["dashboard_rows"] == 20000
    file = Path("artifacts/demo.csv")
    rows = read_intake(file.read_bytes())
    pipe = joblib.load("models/champion.joblib")
    expected = score(rows, pipe)
    page.get_by_role("button", name="Alert triage", exact=True).click()
    upload = page.locator('input[type="file"]')
    with page.expect_response(lambda r: r.url.endswith("/api/infer/csv")) as call:
        upload.set_input_files(file)
    assert call.value.status == 200
    live = pd.DataFrame(call.value.json())
    assert live.IncidentId.tolist() == expected.IncidentId.tolist()
    assert live.prediction.tolist() == expected.prediction.tolist()
    assert live.priority_review.tolist() == expected.priority_review.tolist()
    for col in ["risk_score", *("p_" + grade for grade in CLASSES)]:
        np.testing.assert_allclose(live[col], expected[col], atol=1e-12, rtol=0)
    expect(page.locator(".pagination span")).to_have_text("200 incidents")
    for bad in (rows.iloc[:1].assign(IncidentGrade=CLASSES[0]), rows.iloc[:1].assign(utc_hour=24),
                rows.iloc[:1].assign(intake_alerts=0)):
        with page.expect_response(lambda r: r.url.endswith("/api/infer/csv")) as response:
            upload.set_input_files({"name":"invalid.csv", "mimeType":"text/csv", "buffer":bad.to_csv(index=False).encode()})
        assert response.value.status == 422
        expect(page.locator(".notice.error")).to_be_visible()
        expect(page.locator(".pagination span")).to_have_text("200 incidents")


def main():
    data = json.loads(Path("cloud/web/app/study-summary.json").read_text())
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        browser = pw.chromium.launch(executable_path=str(chrome) if chrome.exists() else shutil.which("google-chrome"))
        page = browser.new_page(reduced_motion="reduce", service_workers="block")
        errors, network = [], []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        def restrict(route):
            if urlsplit(route.request.url).hostname == "127.0.0.1":
                route.continue_()
            else:
                network.append(route.request.url)
                route.abort()
        page.route("**/*", restrict)
        page.goto(URL)
        expect(page.get_by_text("API ready")).to_be_visible()
        def button(name, group=None):
            owner = page.get_by_role("group", name=group, exact=True) if group else page
            return owner.get_by_role("button", name=name, exact=True)
        def choose(name, group):
            b = button(name, group)
            b.click()
            expect(b).to_have_attribute("aria-pressed", "true")
        def table(name):
            return page.get_by_role("table", name=name, exact=True)
        button("Model performance").click()
        view = page.get_by_role("region", name="Model analytics", exact=True)
        expect(view).to_be_visible()
        for width in WIDTHS:
            page.set_viewport_size({"width":width, "height":1024})
            for theme in ("dark", "light"):
                if theme == "light":
                    button("Light mode").click()
                for i, name in enumerate(PANELS):
                    choose(name, "Model analysis")
                    if i == 0:
                        expect(table("Original per-class benchmark").locator("tbody tr")).to_have_count(3)
                        expect(view).to_contain_text(f"{data['original_f1']:.3f}")
                    elif i == 1:
                        for idx in (0, 2, 3, 4, 1):
                            p = data["policies"][idx]
                            choose(str(p["ratio"])+":1", "Missed incident cost ratio")
                            expected = [f"{cell:,}" for row in p["binary"] for cell in row]
                            expect(table("Priority confusion matrix").locator("td")).to_have_text(expected)
                            expect(table("Cost sensitivity").locator(".evidence-highlight")).to_contain_text(f"{p['cost']:,}")
                    elif i == 2:
                        for idx, record in enumerate(data["models"]):
                            row = table("Independent comparison").locator("tbody tr").nth(idx)
                            expect(row).to_contain_text(f"{record['macro_f1']:.3f}")
                            expect(row).to_contain_text(f"{record['cost20']:,}")
                        for idx, record in enumerate(data["merge"]["rows"]):
                            row = table("Joint model comparison").locator("tbody tr").nth(idx)
                            expect(row).to_contain_text(f"{record['macro_f1']:.3f}")
                            expect(row).to_contain_text(f"{record['cost20']:,}")
                    elif i == 3:
                        for group in reversed(data["drift"]):
                            choose(group["name"], "Drift model")
                            expect(table("Daily drift").locator("tbody tr")).to_have_count(len(group["days"]))
                            for kind in ("Unseen", "Missing"):
                                choose(kind, "Corruption type")
                                rows = [r for r in group["stress"] if r["change"] == kind.lower()]
                                for idx, entry in enumerate(rows):
                                    expect(table("Corruption curve").locator("tbody tr").nth(idx)).to_contain_text(f"{entry['macro_f1']:.3f}")
                    elif i == 4:
                        for sample in data["examples"]:
                            expect(table("Local SHAP "+sample["kind"]).locator("tbody tr")).to_have_count(3)
                            expect(view).to_contain_text(f"{sample['risk']:.2%}")
                    else:
                        for caption, field in (("TP recall","tp_recall"), ("Macro F1","macro_f1")):
                            choose(caption, "Acquisition metric")
                            value = data["learning"][-1][field]["entropy"]["mean"]
                            expect(table("Learning curves")).to_contain_text(f"{value:.4f}")
                    assert page.evaluate("document.documentElement.scrollWidth") <= width, (width, theme, name)
                    assert not page.locator(".model-study .panel").evaluate_all(
                        "els => els.some(el => el.scrollWidth > el.clientWidth + 1)"), (width,theme,name)
                    if width in [1440,390]:
                        page.evaluate("window.scrollTo(0, 0)")
                        page.screenshot(path=OUTPUT/f"{i+1}-{width}-{theme}.png", full_page=True, animations="disabled")
                if theme == "light":
                    button("Dark mode").click()
        button("Active learning").click()
        choose("TP recall", "Acquisition metric")
        page.locator(".earlier-trials summary").click()
        expect(page.get_by_role("heading",name="Original development experiment")).to_be_visible()
        page.locator(".earlier-trials summary").click()
        page.set_viewport_size({"width":1440, "height":960})
        test_intake(page)
        assert not errors and not network, (errors, network)
        browser.close()
    print("PASS 60 study layouts, all ratios, models, stress masks, metrics, error examples, prior study, "
          "200-row live probability parity, three rejected uploads with atomic recovery and local-only requests.")


if __name__ == "__main__":
    main()
