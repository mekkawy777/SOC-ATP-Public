"""Run a trusted archived Antigravity model in its matching isolated Python environment."""
import argparse
import json
from pathlib import Path
import numpy as np
import pandas as pd
import joblib
import sklearn
from sklearn.metrics import f1_score


def matrix(frame, model, masked=False):
    schema=model["features"]
    x=frame[schema["categorical"]+schema["numeric"]].copy()
    for c in schema["categorical"]:
        s=x[c].astype(object)
        x[c]=s.where(s.notna() & (s.astype(str).str.strip()!=""),np.nan)
    for c in schema["numeric"]:
        x[c]=pd.to_numeric(x[c],errors="raise").astype(float)
    if masked:
        x["SuspicionLevel"]="Missing"
    result=model["calibrated"].predict_proba(x)
    assert np.allclose(result.sum(1),1)
    return result


def main(root, cohort, output):
    bundle=joblib.load(root/"models/champion.joblib")
    assert sklearn.__version__ == bundle["sklearn_version"], (sklearn.__version__,bundle["sklearn_version"])
    old=pd.read_parquet(root/"data/processed/test.parquet")
    truth=old.IncidentGrade
    historical=matrix(old,bundle)
    expected=json.loads((root/"artifacts/metrics.json").read_text())["champion_calibrated_test"]["classification"]["macro avg"]["f1-score"]
    reported=f1_score(truth,np.array(bundle["classes"])[historical.argmax(1)],average="macro")
    assert abs(reported-expected)<1e-10,(reported,expected)
    data=pd.read_parquet(cohort)
    columns=list(bundle["classes"])
    p=matrix(data,bundle)
    missing=matrix(data,bundle,True)
    result=pd.DataFrame({f"ag_{c}":p[:,i] for i,c in enumerate(columns)} |
                        {f"ag_masked_{c}":missing[:,i] for i,c in enumerate(columns)})
    result.to_parquet(output,index=False)
    print("Antigravity historical macro F1 reproduced",reported,"threshold",bundle["threshold"],
          "shared records",len(result),"sklearn",sklearn.__version__)
    (output.parent/"ag_metadata.json").write_text(json.dumps(dict(sklearn=sklearn.__version__,
       threshold=bundle["threshold"],original_macro_f1=reported,original_test_n=len(old),features=bundle["features"],
       environment={"numpy":np.__version__,"pandas":pd.__version__,"joblib":joblib.__version__}),indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--cohort",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    main(a.root,a.cohort,a.output)
