"""Exercise the trained Streamlit app and its SHAP view."""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from sentinelai.explainability import explain
from sentinelai.inference import read_intake, score


def main():
    bundle = joblib.load("models/champion.joblib")
    frame = read_intake(Path("artifacts/demo.csv").read_bytes())
    ranked = score(frame, bundle)
    assert len(ranked) == len(frame)
    assert ranked.risk_score.is_monotonic_decreasing
    columns = [f"p_{label}" for label in bundle["calibrated"].classes_]
    np.testing.assert_allclose(ranked[columns].sum(axis=1), 1)
    background = pd.read_csv("artifacts/shap_background.csv")
    values = explain(bundle, ranked.iloc[0], background)
    assert values.shape == (7, 2)
    assert np.isfinite(values["SHAP contribution"]).all()
    app = AppTest.from_file("app/main.py", default_timeout=60).run()
    assert not app.exception, [exc.message for exc in app.exception]
    assert [tab.label for tab in app.tabs] == [
        "Alert queue", "Investigation", "Model analytics", "Feedback history", "Active learning", "Business impact"
    ]
    charts_before = len(app.get("plotly_chart"))
    next(button for button in app.button if button.label == "Explain True Positive probability").click().run()
    assert not app.exception, [exc.message for exc in app.exception]
    assert len(app.get("plotly_chart")) == charts_before + 1
    print(f"Verified {len(frame)} scored incidents, normalized probabilities, SHAP and six Streamlit tabs.")


if __name__ == "__main__":
    main()
