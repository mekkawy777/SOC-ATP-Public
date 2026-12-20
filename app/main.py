import json
from hashlib import file_digest
from pathlib import Path

import os

import joblib
import pandas as pd
import plotly.express as px
import streamlit as st

from sentinelai.business import forecast
from sentinelai.study_view import read_view, comparison as show_study, acquisition
from sentinelai.summaries import assist, summary_facts
from sentinelai.data import CLASSES, FEATURES
from sentinelai.active_learning import entropy, train_candidate
from sentinelai.model_registry import active_path, candidate_history, promote, rollback, save_candidate
from sentinelai.feedback import history, record
from sentinelai.inference import read_intake, score

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "models"
MODEL = active_path(REGISTRY)
DEVELOPMENT = ROOT / "data/processed"
POOL_DB = ROOT / "artifacts/pool_reviews.sqlite"
DEMO = ROOT / "artifacts/demo.csv"
DB = ROOT / "artifacts/reviews.sqlite"

st.set_page_config(page_title="SOC-ATP", page_icon="🛡️", layout="wide")
st.title("SOC-ATP")
st.caption("SOC incident triage and analyst review")

if not MODEL.exists() or not DEMO.exists():
    st.info("Train the GUIDE benchmark to unlock scoring and analyst review.")
    st.code("PYTHONPATH=src .venv/bin/python scripts/train_models.py")
    st.stop()


@st.cache_resource
def load_bundle(modified_ns):
    return joblib.load(MODEL)


bundle = load_bundle(MODEL.stat().st_mtime_ns)
demo = read_intake(DEMO.read_bytes())
upload = st.sidebar.file_uploader("Incident intake CSV", type=["csv"])
try:
    intake = read_intake(upload.getvalue()) if upload else demo
    ranked = score(intake, bundle)
except (ValueError, UnicodeError, pd.errors.ParserError) as exc:
    st.error(str(exc))
    st.stop()

st.sidebar.caption("Dataset · " + ("Uploaded incidents" if upload else "Held-out GUIDE demo"))
with st.sidebar.expander("About this prototype"):
    st.write("AI SOC Alert Triage and Prioritization")
    st.write("Microsoft GUIDE v2 · CDLA-Permissive-2.0")
    st.write(f"Active model: {bundle.get('version', 'initial')} · {bundle['name']}")
    st.write("Verify evidence and record your own disposition before escalating a case.")
queue, investigation, analytics, feedback, learning, business = st.tabs(
    ["Alert queue", "Investigation", "Model analytics", "Feedback history", "Active learning", "Business impact"]
)

with queue:
    first, second, third = st.columns(3)
    first.metric("Incidents", len(ranked))
    second.metric("Priority review", int(ranked["priority_review"].sum()))
    third.metric("Review threshold", f"{bundle['threshold']:.1%}")
    priority_only = st.checkbox("Show priority review only")
    visible = ranked.loc[ranked["priority_review"]] if priority_only else ranked
    allowed = st.multiselect("Predicted grade", CLASSES)
    if allowed:
        visible = visible.loc[visible["prediction"].isin(allowed)]
    export = visible.copy()
    for column in export.select_dtypes(include=["object", "string"]):
        values = export[column].astype("string")
        flagged = values.str.match(r"^[\s]*[=+@-]", na=False)
        export[column] = values.where(~flagged, "'" + values)
    st.download_button("Export visible queue", export.to_csv(index=False), "soc-atp-queue.csv",
                       mime="text/csv")
    st.dataframe(visible[["OrgId", "IncidentId", "AlertId", "Category", "prediction",
                          "risk_score", "priority_review"]], hide_index=True,
                 column_config={"risk_score": st.column_config.NumberColumn("Risk / 100", format="%.1f")})

with investigation:
    position = st.selectbox("Review incident", options=range(len(ranked)),
                            format_func=lambda i: f"{ranked.iloc[i]['OrgId']} / {ranked.iloc[i]['IncidentId']}")
    row = ranked.iloc[position]
    st.write(f"Model prediction **{row['prediction']}** · TP probability **{row['p_TruePositive']:.1%}**")
    st.dataframe(row[FEATURES].astype("string").rename("Intake value"), use_container_width=True)
    attribution = None
    if st.button("Explain True Positive probability"):
        from sentinelai.explainability import explain
        with st.spinner("Calculating SHAP contributions"):
            attribution = explain(bundle, row, pd.read_csv(ROOT / "artifacts/shap_background.csv"))
        st.caption("SHAP contributions refer to the model probability before calibration.")
        st.plotly_chart(px.bar(attribution, x="SHAP contribution", y="Feature", orientation="h"))
    use_local = st.checkbox("Use configured local Ollama", disabled=not os.environ.get("SENTINELAI_OLLAMA_MODEL"))
    source, summary = assist(summary_facts(row, attribution), use_local=use_local)
    st.caption(source)
    st.write(summary)
    with st.form("analyst_review", clear_on_submit=True):
        analyst = st.text_input("Analyst name", max_chars=80)
        confirmed = st.selectbox("Analyst label", CLASSES, index=None)
        status = st.selectbox("Investigation status", ["In review", "Reviewed", "Escalated"])
        note = st.text_area("Review note", max_chars=1000)
        if st.form_submit_button("Save review"):
            try:
                record(DB, row, confirmed, analyst, note, status, bundle.get("version", bundle["name"]))
                st.success("Review saved.")
            except ValueError as exc:
                st.error(str(exc))

study = read_view(ROOT)
with analytics:
    show_study(study)
    metrics = pd.read_json(ROOT / "artifacts/metrics.json", typ="series")
    st.subheader("Original Random Forest evaluation")
    st.dataframe(pd.DataFrame(metrics["comparison"]).T)
    lab = metrics["calibrated_test"]["confusion_labels"]
    matrix = pd.DataFrame(metrics["calibrated_test"]["confusion_matrix"], index=lab, columns=lab)
    first, second = st.columns(2)
    first.plotly_chart(px.imshow(matrix, text_auto=True, labels={"x": "Prediction", "y": "Actual"},
                                 title="Temporal holdout confusion matrix"))
    rank = pd.DataFrame(metrics["calibrated_test"]["ranking"]).T.reset_index(names="k")
    second.plotly_chart(px.line(rank, x="k", y=["precision", "recall"], markers=True,
                               title="Queue performance by review capacity"))
    pr_path = ROOT / "artifacts/precision_recall.csv"
    reliability_path = ROOT / "artifacts/reliability.csv"
    if pr_path.exists() and reliability_path.exists():
        pr, reliability = st.columns(2)
        pr.plotly_chart(px.line(pd.read_csv(pr_path), x="recall", y="precision",
                               color="grade", title="One-vs-rest precision and recall"))
        figure = px.line(pd.read_csv(reliability_path), x="mean_predicted",
                         y="observed_frequency", color="model", markers=True,
                         title="True Positive reliability")
        figure.add_shape(type="line", x0=0, y0=0, x1=1, y1=1,
                         line={"color": "#A0ADC0", "dash": "dash"})
        reliability.plotly_chart(figure)
    importance = ROOT / "artifacts/global_shap.csv"
    if importance.exists():
        st.plotly_chart(px.bar(pd.read_csv(importance).sort_values("mean_absolute_shap"),
                               x="mean_absolute_shap", y="feature", orientation="h",
                               title="Global SHAP on 64 temporal holdout incidents",
                               labels={"mean_absolute_shap": "Mean absolute TP contribution"}))
        st.caption("Contributions explain the model output before calibration.")
    st.json(metrics["calibrated_test"], expanded=False)

with feedback:
    reviews = history(DB)
    if reviews:
        st.dataframe(pd.DataFrame(reviews).drop(columns="features"), hide_index=True)
    else:
        st.info("Analyst decisions will appear here after the first review.")


with learning:
    acquisition(study)
    if not (DEVELOPMENT / "pool.parquet").exists():
        st.info("Run benchmark training to create a development-only review pool.")
    else:
        pool = pd.read_parquet(DEVELOPMENT / "pool.parquet")
        pool_ranked = score(pool, bundle)
        pool_ranked["entropy"] = entropy(bundle["calibrated"].predict_proba(pool_ranked[FEATURES]))
        prior = history(POOL_DB)
        seen = {(entry["organization"], entry["incident"]) for entry in prior
                if entry["status"] == "Reviewed"}
        pending = pool_ranked.loc[[
            (str(org), str(inc)) not in seen
            for org, inc in zip(pool_ranked.OrgId, pool_ranked.IncidentId)
        ]].sort_values("entropy", ascending=False).head(30)
        st.metric("Reviewed development incidents", len(seen))
        experiment_path = ROOT / "artifacts/active_learning.json"
        if experiment_path.exists():
            with st.expander("Earlier acquisition experiment"):
                rounds = pd.DataFrame(json.loads(experiment_path.read_text())["rounds"])
                averages = rounds.groupby(["labels", "strategy"], as_index=False)[
                    ["macro_f1", "tp_recall"]
                ].mean()
                measure = st.radio("Development metric", ["macro_f1", "tp_recall"], horizontal=True)
                st.plotly_chart(px.line(averages, x="labels", y=measure, color="strategy", markers=True))
                st.caption("These historical trials shared a starting sample. See the paired comparison above.")

        if not pending.empty:
            index = st.selectbox("Uncertain development incident", pending.index,
                                 format_func=lambda i: f"{pending.loc[i, 'OrgId']} / {pending.loc[i, 'IncidentId']}")
            example = pending.loc[index]
            st.dataframe(example[FEATURES].astype("string").rename("Intake value"))
            with st.form("pool_review"):
                reviewer = st.text_input("Development reviewer", max_chars=80)
                label = st.selectbox("Confirmed development label", CLASSES, index=None)
                if st.form_submit_button("Save development label"):
                    try:
                        record(POOL_DB, example, label, reviewer, "", "Reviewed",
                               bundle.get("version", "initial"))
                        st.rerun()
                    except ValueError as exc:
                        st.error(str(exc))
        if st.button("Train candidate", disabled=not seen):
            with st.spinner("Refitting and evaluating candidate"):
                partitions = {
                    name: pd.read_parquet(DEVELOPMENT / f"{name}.parquet")
                    for name in ("base", "gate", "calibration", "policy")
                }
                candidate, comparison = train_candidate(
                    bundle["pipeline"], bundle, pool=pool, reviews=prior, **partitions
                )
                with MODEL.open("rb") as source:
                    parent_sha = file_digest(source, "sha256").hexdigest()
                version = save_candidate(REGISTRY, candidate, comparison | {
                    "parent": bundle.get("version", "initial"),
                    "parent_sha256": parent_sha,
                    "feature_schema": FEATURES, "class_mapping": list(CLASSES),
                    "threshold": candidate["threshold"], "algorithm": candidate["name"],
                })
                st.success(f"Saved candidate {version}.")
        candidates = candidate_history(REGISTRY)
        if candidates:
            versions = {candidate["version"]: candidate for candidate in candidates}
            selected = st.selectbox("Saved candidate", list(versions),
                                    format_func=lambda version: version[:12])
            comparison = versions[selected]
            st.json(comparison, expanded=False)
            eligible = comparison.get("eligible", False) and (
                comparison.get("parent") == bundle.get("version", "initial")
            )
            if st.button("Promote validated candidate", disabled=not eligible):
                try:
                    promote(REGISTRY, selected)
                    st.rerun()
                except ValueError as exc:
                    st.error(str(exc))
        if st.button("Roll back active model", disabled=MODEL.name == "champion.joblib"):
            try:
                rollback(REGISTRY)
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))


with business:
    st.caption("Scenario estimates use probabilities from the currently loaded queue.")
    left, middle, right = st.columns(3)
    minutes = left.number_input("Minutes per review", min_value=1, max_value=120, value=5)
    hourly = middle.number_input("Labor cost per hour", min_value=0, value=60)
    missed = right.number_input("Cost per missed True Positive", min_value=0, value=100)
    threshold = st.slider("Scenario review threshold", 0.0, 1.0, float(bundle["threshold"]), 0.01)
    probabilities = ranked["p_TruePositive"]
    estimate = forecast(probabilities, threshold, minutes, hourly, missed)
    first, second, third = st.columns(3)
    first.metric("Immediate reviews", estimate["review_count"])
    second.metric("Estimated hours deferred", f"{estimate['deferred_hours']:.1f}")
    third.metric("Estimated scenario cost", f"{estimate['estimated_cost']:,.0f}")
    sensitivity = pd.DataFrame([
        forecast(probabilities, step / 100, minutes, hourly, missed) | {"Threshold": step / 100}
        for step in range(0, 101, 5)
    ])
    st.plotly_chart(px.line(sensitivity, x="Threshold", y="estimated_cost",
                            labels={"estimated_cost": "Estimated scenario cost"}))
