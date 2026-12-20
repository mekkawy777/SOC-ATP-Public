"""Fixed common-cohort comparison for both recovered implementations."""
import argparse
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sentinelai.data import FEATURES, CLASSES, LABEL, fingerprint
from sentinelai.study import RATIOS, RESULTS, STUDY, full_metrics, probabilities, save
from scripts.evaluate_study import by_organization

def evaluate(folder):
    core=pd.read_parquet(folder/"common_codex.parquet")
    meta=json.loads((folder/"cohort.json").read_text())
    assert len(core)==meta["n"]
    for name,digest in meta["files"].items():
        assert fingerprint(folder/name)==digest
    ag=json.loads((folder/"ag_metadata.json").read_text())
    scores=pd.read_parquet(folder/"ag_scores.parquet")
    lock=json.loads((RESULTS/"lock.json").read_text())
    original=joblib.load("models/champion.joblib")
    nominee=joblib.load(STUDY/"models"/(lock["winner"]+".joblib"))
    pred={"codex":probabilities(original["calibrated"],core,FEATURES),
          "enriched":probabilities(nominee["calibrated"],core,nominee["inputs"])}
    for model in ("ag","ag_masked"):
        pred[model]=scores[[f"{model}_{c}" for c in CLASSES]].to_numpy()
    cuts={"codex":str(original["threshold"]),"enriched":nominee["cuts"]["20"],"ag":ag["threshold"],"ag_masked":ag["threshold"]}
    result={}
    for name,prob in pred.items():
        # For cross-implementation comparison evaluate the frozen 20:1 policy only.
        report=full_metrics(core,prob,{str(r):float(cuts[name]) for r in RATIOS})
        report["operating_point"]=report.pop("policies")[1]
        result[name]=report
        print(name, {k:round(report[k],6) for k in ("macro_f1","tp_recall","precision100","brier","cost20")},flush=True)
    contrast={k:dict(delta=result[k]["macro_f1"]-result["codex"]["macro_f1"],
                  **by_organization(core,pred[k],pred["codex"])) for k in pred if k!="codex"}
    replay=pd.DataFrame({"actual":core[LABEL]})
    for name,p in pred.items():
        for i,k in enumerate(CLASSES):replay[f"{name}_{k}"]=p[:,i]
    replay.to_parquet(RESULTS/"merge_scores.parquet",index=False)
    result_meta=dict(cohort=meta,antigravity=ag,models=result,contrasts=contrast,
        deployed="codex", protocol_sha256=fingerprint(Path("docs/research/MERGE_PROTOCOL.md")),
        score_sha256=fingerprint(RESULTS/"merge_scores.parquet"),
        reasons=["SuspicionLevel provenance lacks assignment time","Antigravity historical extraction dropped unlabeled evidence prior to intake aggregation",
                 "New fields are not available in the existing seven-field intake and approved development pool",
                 "Frozen model compatibility requires distinct sklearn releases"])
    save(RESULTS/"merge.json",result_meta)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--folder",type=Path,required=True)
    evaluate(p.parse_args().folder)
