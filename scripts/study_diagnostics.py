"""Post-selection diagnostics. Read saved evaluation scores, never change the locked candidates."""
import json
from pathlib import Path
from time import perf_counter,process_time
import joblib
import numpy as np
import pandas as pd
import psutil
from sklearn.metrics import confusion_matrix,f1_score
from sentinelai.data import CLASSES,FEATURES,KEY,LABEL,fingerprint
from sentinelai.study import (STUDY,RESULTS,TP,NAMES,ENRICHED,DEVICE,IDENTITY,RULES,
                              TACTICS,CONTEXT,probabilities,read_part,save,policy)


def verify():
    results=json.loads((RESULTS/"results.json").read_text())
    lock=json.loads((RESULTS/"lock.json").read_text())
    assert results["selection_sha256"]==fingerprint(RESULTS/"lock.json")
    assert results["score_digest"]==fingerprint(RESULTS/"holdout_scores.parquet")
    s=pd.read_parquet(RESULTS/"holdout_scores.parquet")
    d=read_part("unopened")
    fit=read_part("fit")
    val=read_part("selection")
    assert s.actual.tolist()==d[LABEL].tolist()
    old=next(Path("data/processed").glob("intake-v1-*-0.08.parquet"))
    old_keys=pd.read_parquet(old,columns=KEY)
    assert all(not len(old_keys.merge(part[KEY])) for part in
               (fit,read_part("calibrate"),read_part("policy"),val,d))
    assert not set(ENRICHED)&{"OrgId","AlertId","IncidentId","AccountSid","AccountName","DeviceId","IncidentGrade"}
    y=s.actual.to_numpy()
    per_model={}
    current=psutil.Process()
    for name,released in results["models"].items():
        pr=s[[f"{name}_{label}" for label in CLASSES]].to_numpy()
        assert np.allclose(pr.sum(1),1.) and np.isfinite(pr).all()
        pred=np.array(CLASSES)[pr.argmax(1)]
        assert np.isclose(f1_score(y,pred,average="macro"),released["macro_f1"])
        assert confusion_matrix(y,pred,labels=CLASSES).tolist()==released["confusion_matrix"]
        risk=pr[:,CLASSES.index(TP)]
        for decisions in released["policies"]:
            cut=decisions["threshold"]
            assert policy(y,risk,cut,decisions["ratio"])==decisions
        order=np.argsort(-risk,kind="stable")
        for k,row in released["ranking"].items():
            index=order[:int(k)]
            assert (y[index]==TP).sum()/len(index)==row["precision"]
            assert (y[index]==TP).sum()/(y==TP).sum()==row["recall"]
        top=d.iloc[order[:100]]
        dominant=top.OrgId.value_counts().index[0]
        other=order[d.OrgId.to_numpy()[order]!=dominant][:100]
        cutoff=risk[order[99]]
        per_model[name]=dict(top100_orgs=int(top.OrgId.nunique()),top100_detectors=int(top.DetectorId.nunique()),
                             max_single_org_count=int(top.OrgId.value_counts().max()),
                             max_single_detector_count=int(top.DetectorId.value_counts().max()),
                             boundary_ties=int((risk==cutoff).sum()),excluding_largest_org_precision=float((y[other]==TP).mean()))
        path=Path("models/champion.joblib") if name=="rf0" else STUDY/"models"/(name+".joblib")
        expected=lock["frozen_digest"] if name=="rf0" else lock["nominees"][name]["digest"]
        assert fingerprint(path)==expected
        bundle=joblib.load(path)
        inputs=bundle.get("inputs",FEATURES)
        estimator=bundle["calibrated"]
        sample=val.head(200)
        probabilities(estimator,sample,inputs)
        latencies=[];cpu=[];rss=[]
        for _ in range(15):
            t0,c0=perf_counter(),process_time()
            probabilities(estimator,sample,inputs)
            latencies.append((perf_counter()-t0)*1000)
            cpu.append((process_time()-c0)*1000)
            rss.append(current.memory_info().rss)
        per_model[name]["resource"]=dict(median_ms=np.median(latencies),p95_ms=np.quantile(latencies,.95),
              median_cpu_ms=np.median(cpu),sampled_process_mib=max(rss)/2**20,artifact_bytes=path.stat().st_size)
        if name==lock["winner"]:
            ref=val.sample(n=3000,random_state=42).reset_index(drop=True)
            def f1(x):
                scored=np.array(CLASSES)[probabilities(estimator,x,inputs).argmax(1)]
                return f1_score(ref[LABEL],scored,average="macro")
            clean=f1(ref)
            drops=[]
            for block,cols in [("Detector and title",RULES),("Category",["Category"]),
                    ("Technique tags",TACTICS),("Clock",["utc_weekday","utc_hour"]),
                    ("User context",IDENTITY),("Device context",DEVICE),("Intake counts",["intake_evidence",*CONTEXT]),
                    ("Entity and role",["EntityType","EvidenceRole"])]:
                imp=[]
                for seed in range(42,47):
                    copy=ref.copy()
                    idx=np.random.default_rng(seed).permutation(len(ref))
                    copy[cols]=ref.iloc[idx][cols].reset_index(drop=True)
                    imp.append(clean-f1(copy))
                drops.append(dict(group=block,columns=cols,mean_drop=np.mean(imp),sd=np.std(imp,ddof=1)))
            per_model[name]["selection_permutation"]=sorted(drops,key=lambda x:-x["mean_drop"])
    save(RESULTS/"diagnostics.json",dict(models=per_model,old_key_overlap=0,stable_tie_order="Timestamp, OrgId, IncidentId",
        latency="15 warm 200-row selection predictions. CPU for the Python process. Shared process RSS includes earlier allocations.",
        sensitivity="Post hoc ranking sensitivity. Exclude the most frequent organization in each model's own top 100.",
        importance="Nominee only. Five paired group shuffles, 3000 selection rows, mean macro F1 decrease."))
    print("Verified historical disjointness, stored matrix, ranking and all 30 policies.")
    for name,row in per_model.items():
        print(name,"other",row["excluding_largest_org_precision"],"p50",row["resource"]["median_ms"])
    print("Grouped shuffles",per_model[lock["winner"]]["selection_permutation"])


if __name__=="__main__":
    verify()
