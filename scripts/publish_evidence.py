"""Generate the local dashboards' aggregate-only study view from verified measurements."""
import json
from pathlib import Path
from sentinelai.study import RESULTS,TP,save
from sentinelai.data import CLASSES,fingerprint

TARGET=Path("cloud/web/app/study-summary.json")


def evidence():
    def load(name):return json.loads((RESULTS/(name+".json")).read_text())
    benchmark=load("champion")
    independent=load("results")
    acquisition=load("learning")
    attempts=load("lifecycle")["attempts"]
    search=load("search")
    details=load("diagnostics")["models"]
    original=json.loads(Path("artifacts/metrics.json").read_text())
    assert fingerprint(RESULTS/"lock.json")==independent["selection_sha256"]
    assert benchmark["artifact_sha256"]==fingerprint(Path("models/champion.joblib"))
    names={"base":"Logistic · 7 fields","rf0":"Deployed forest","lr":"Logistic · enriched",
           "rf":"Forest · enriched","lgb":"LightGBM","cat":"CatBoost"}
    rows=[]
    for key,label in names.items():
        record=independent["models"][key]
        rows.append(dict(key=key,name=label,raw_f1=record["raw"]["macro_f1"],pr_auc=record["pr"][TP]["pr_auc"],
                         **{k:record[k] for k in ("macro_f1","tp_recall","brier","precision100","cost20","weighted_f1")},
                         top_orgs=details[key]["top100_orgs"],review=record["policies"][1],
                         macro_cv=max(row["macro_f1"] for row in search["trials"][key]) if key in search["trials"] else None))
    drift=[]
    for key in ("rf0",independent["nominee"]):
        rec=independent["models"][key]
        def subset(entry):
            return {k:entry[k] for k in ("n","macro_f1","tp_recall")} | {
                "reviewed":entry["operational"]["reviewed"],"missed":entry["operational"]["missed"],
                "recall":entry["operational"]["recall"],"cost":entry["operational"]["cost"]}
        drift.append(dict(name=names[key],days=[subset(j)|{"day":j["day"]} for j in rec["drift"]["days"]],
                  support=[subset(j)|{"group":j["group"]} for j in rec["drift"]["support"]],
                  stress=[subset(j)|dict(percent=j["percent"],change=j["change"]) for j in rec["robustness"]]))
    merge=load("merge")
    merge_names={"codex":"Deployed forest","enriched":"Enriched Codex forest","ag":"Antigravity forest","ag_masked":"Antigravity · masked suspicion"}
    merged=[dict(name=merge_names[key], **{f:rec[f] for f in ("macro_f1","tp_recall","precision100","brier","cost20")},
                 reviewed=rec["operating_point"]["reviewed"],missed=rec["operating_point"]["missed"])
            for key,rec in merge["models"].items()]
    history=benchmark["benchmark"]
    base=original["baseline_test"]["classification"]
    return dict(baseline=base["macro avg"]["f1-score"],threshold=original["threshold"],original_n=history["n"],
             original_f1=history["macro_f1"],classes=list(CLASSES),
             baseline_classes=[base[c] for c in CLASSES],classes_report=[history["classification"][c] for c in CLASSES],
             original_recall=history["tp_recall"],original_brier=history["brier"],original_pr=history["pr"][TP]["pr_auc"],
             policies=history["policies"],independent_n=independent["n"],nominee=independent["nominee"],
             contrast=independent["contrasts"]["rf0"],models=rows,drift=drift,
             shap=benchmark["global_shap"],examples=benchmark["errors"],
             pairs=acquisition["repetitions"],learning=acquisition["summary"],
             merge=dict(n=merge["cohort"]["n"],rows=merged,contrasts=merge["contrasts"]),
             lifecycle=dict(pass_count=sum(m["eligible"] for m in attempts),total=len(attempts)))


if __name__=="__main__":
    save(TARGET,evidence())
    print("Saved measured, aggregate-only analytics", TARGET)
