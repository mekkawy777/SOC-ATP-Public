"""Read the same aggregate measurements as the primary browser, with no research packages."""
import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


def read_view(root: Path):
    path = root / "cloud/web/app/study-summary.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    st.warning("The research summary is missing. Restore the complete release to see it.")
    return None


def comparison(data):
    if not data:
        return
    st.subheader("Original benchmark and priority policy")
    st.caption("These fixed results describe the original release. A locally promoted model can differ.")
    original = data["policies"][1]
    for col, label, value in zip(
        st.columns(4), ("Logistic macro F1", "Forest macro F1", "TP grade recall", "TP priority recall"),
        (f"{data['baseline']:.3f}", f"{data['original_f1']:.3f}",
         f"{data['original_recall']:.1%}", f"{original['recall']:.1%}")
    ):
        col.metric(label, value)
    with st.expander("Validation thresholds and review costs", expanded=True):
        st.caption("One unit per immediate review plus the penalty for each deferred genuine incident. "
                   "Five minutes per review is an assumption. Deferred hours are not realized savings.")
        ratios = [p["ratio"] for p in data["policies"]]
        ratio = st.radio("Miss cost per review", ratios, index=1, horizontal=True, format_func=lambda x: f"{x}:1")
        item = data["policies"][ratios.index(ratio)]
        st.write(f"At {item['threshold']:.1%} risk, {item['surfaced']:,} genuine incidents enter the priority "
                 f"queue and {item['missed']:,} fall below the cutoff. The live policy is unchanged.")
        st.table(pd.DataFrame(item["binary"], index=["Other", "Genuine"], columns=["Defer", "Review"]))
        columns = ["ratio", "threshold", "reviewed", "deferred", "surfaced", "missed", "hours", "deferred_hours", "cost"]
        st.dataframe(pd.DataFrame(data["policies"])[columns], hide_index=True)
        st.caption(f"Review all {data['original_n']:,} incidents for {item['review_all_cost']:,} units "
                   f"and {item['review_all_hours']:.1f} hours. No genuine incidents are deferred.")
    with st.expander("Independent study and operational drift"):
        st.write(f"The validation-selected enriched forest improved macro F1 by {data['contrast']['delta']:.3f} "
                 f"on {data['independent_n']:,} separate incidents. The current intake lacks its extra fields. "
                 "The original forest remains the released model.")
        st.dataframe(pd.DataFrame(data["models"])[["name", "raw_f1", "macro_f1", "weighted_f1",
                     "tp_recall", "precision100", "pr_auc", "brier", "cost20"]], hide_index=True)
        st.subheader("Cross-implementation evaluation")
        st.caption(f"Both recovered implementations scored {data['merge']['n']:,} new incident keys. "
                   "SuspicionLevel assignment time is undocumented. The approved intake schema is unchanged.")
        st.dataframe(pd.DataFrame(data["merge"]["rows"]), hide_index=True)
        names = [v["name"] for v in data["drift"]]
        model = st.selectbox("Drift model", names)
        group = data["drift"][names.index(model)]
        st.caption("Daily slices use published UTC timestamps. First and last days are partial.")
        st.plotly_chart(px.line(pd.DataFrame(group["days"]), x="day", y=["macro_f1", "tp_recall"],
                                markers=True, title="Published calendar days"))
        st.caption("Detector groups reflect exposure in the study fitting period.")
        st.dataframe(pd.DataFrame(group["support"]), hide_index=True)
        st.caption("Missing and unknown category tests use the same nested masks at each level.")
        st.dataframe(pd.DataFrame(group["stress"]), hide_index=True)
    with st.expander("Priority errors and local SHAP"):
        for record in data["examples"]:
            st.write(f"{record['kind'].replace('_', ' ').title()} · {record['actual']} · "
                     f"calibrated risk {record['risk']:.2%}")
            st.caption(f"Raw TP probability moves from {record['expected_raw']:.4f} to {record['raw_p']:.4f}.")
            st.table(pd.Series(record["contribution"], name="Signed SHAP contribution").to_frame())


def acquisition(data):
    if not data:
        return
    with st.expander("Paired learning curves", expanded=True):
        metric = st.radio("Acquisition outcome", ["macro_f1", "tp_recall"], horizontal=True)
        records = pd.DataFrame([
            dict(labels=r["added"], strategy=k, mean=r[metric][k]["mean"], sd=r[metric][k]["sd"])
            for r in data["learning"] for k in ("entropy", "random")
        ])
        st.plotly_chart(px.line(records, x="labels", y="mean", color="strategy", error_y="sd",
                                markers=True, title="Additional labels and gate performance"))
        last = data["learning"][-1][metric]
        low, high = last["paired_ci95"]
        st.caption(f"{data['pairs']} independently seeded pairs with historical labels. Bars show sample SD. "
                   f"At 400 labels the mean paired gain was {last['delta']:.5f} "
                   f"(95% interval {low:.5f} to {high:.5f}). The comparison is inconclusive.")
