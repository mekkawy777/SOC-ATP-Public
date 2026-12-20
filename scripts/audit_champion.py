"""Verify historical metrics without fitting the incumbent or changing its recorded threshold."""
from pathlib import Path
import json
import platform
import time
import joblib
import numpy as np
import pandas as pd
import psutil
from sentinelai.data import CLASSES,FEATURES,LABEL,model_inputs,temporal_split,fingerprint
from sentinelai.evaluation import TP,select_threshold
from sentinelai.inference import score
from sentinelai.study import RATIOS, RESULTS, full_metrics, probabilities, save


def benchmark(model):
    process=psutil.Process()
    starting=process.memory_info().rss
    start=time.perf_counter()
    bundle=joblib.load(model)
    load=time.perf_counter()-start
    sample=pd.read_csv("artifacts/demo.csv",dtype={"OrgId":str,"IncidentId":str,"AlertId":str})
    assert len(sample)==200
    sample["Timestamp"]=pd.to_datetime(sample["Timestamp"],utc=True)
    batches=[]
    for n in (1,200):
        frame=sample.head(n)
        score(frame,bundle)
        wall=[];cpu=[];rss=[]
        for _ in range(25):
            t,c=time.perf_counter(),time.process_time()
            scored=score(frame,bundle)
            wall.append((time.perf_counter()-t)*1000)
            cpu.append((time.process_time()-c)*1000)
            rss.append(process.memory_info().rss)
            assert len(scored)==n
        batches.append(dict(n=n,median_ms=np.median(wall),p95_ms=np.quantile(wall,.95),
                            cpu_ms=np.median(cpu),max_sampled_rss_mib=max(rss)/2**20))
    return bundle,dict(system=platform.system(),architecture=platform.machine(),python=platform.python_version(),
                        clock="perf_counter",pid_rss_before_mib=starting/2**20,model_bytes=model.stat().st_size,
                        model_load_ms=1000*load,repeats=25,batches=batches)


def main():
    path=Path("models/champion.joblib")
    bundle,resources=benchmark(path)
    facts=json.loads(Path("artifacts/metrics.json").read_text())
    test=temporal_split(pd.read_parquet(next(Path("data/processed").glob("intake-v1-*-0.08.parquet"))))[-1]
    validation=pd.read_parquet("data/processed/policy.parquet")
    scores=probabilities(bundle["calibrated"],validation,FEATURES)[:,CLASSES.index(TP)]
    cutoffs={str(k):select_threshold(validation[LABEL],scores,missed_tp_cost=k)[0] for k in RATIOS}
    assert cutoffs["20"]==bundle["threshold"]==facts["threshold"]
    pr=probabilities(bundle["calibrated"],test,FEATURES)
    report=full_metrics(test,pr,cutoffs)
    prior=facts["calibrated_test"]
    assert report["confusion_matrix"]==prior["confusion_matrix"]
    assert report["policies"][1]["reviewed"]==facts["test_review_count"]
    assert report["policies"][1]["missed"]==facts["test_tp_below_threshold"]
    for k in ("25","50","100"):
        assert report["ranking"][k]==prior["ranking"][k]
    assert np.isclose(report["macro_f1"],prior["classification"]["macro avg"]["f1-score"],rtol=0,atol=1e-12)
    from sentinelai.explainability import explain_batch
    reference=pd.read_csv("artifacts/shap_background.csv")
    raw=bundle["pipeline"]
    expected=probabilities(raw,reference,FEATURES)[:,CLASSES.index(TP)].mean()
    truth=test[LABEL].eq(TP).to_numpy()
    ptp=pr[:,CLASSES.index(TP)]
    predicted=np.array(CLASSES)[pr.argmax(1)]
    false_priority=(~truth)&(predicted==TP)&(ptp>=cutoffs["20"])
    missed=truth&(predicted!=TP)&(ptp<cutoffs["20"])
    positions=[np.flatnonzero(mask)[np.argmax(ptp[mask])] for mask in (false_priority,missed)]
    cases=test.iloc[positions]
    attr=explain_batch(bundle,cases,reference)
    raw_p=probabilities(raw,cases,FEATURES)[:,CLASSES.index(TP)]
    np.testing.assert_allclose(expected+attr.sum(1),raw_p,atol=1e-8)
    examples=[]
    for i,j in enumerate(positions):
        examples.append(dict(kind=["false_positive","false_negative"][i],actual=test.iloc[j][LABEL],
                             predicted=predicted[j],priority=bool(ptp[j]>=cutoffs["20"]),risk=ptp[j],
                             expected_raw=expected,raw_p=raw_p[i],features=cases.iloc[i][FEATURES].to_dict(),
                             contribution=attr.iloc[i].to_dict()))
    # Reproduce the archived global SHAP estimates on the original seeded rows.
    values=explain_batch(bundle,test.sample(n=64,random_state=42),reference)
    saved=pd.read_csv("artifacts/global_shap.csv").set_index("feature")
    np.testing.assert_allclose(values.abs().mean()[saved.index],saved.mean_absolute_shap,atol=1e-8)
    result=dict(artifact_sha256=fingerprint(path),benchmark=report,resources=resources,errors=examples,
                global_shap=saved.reset_index().to_dict(orient="records"),background=len(reference),sample=64)
    save(RESULTS/"champion.json",result)
    print("Verified historical threshold matrix",report["policies"][1]["binary"],"and SHAP additivity")
    for row in report["policies"]:print(row["ratio"],row["threshold"],row["reviewed"],row["missed"],row["cost"])
    print(resources)


if __name__=="__main__":
    main()
