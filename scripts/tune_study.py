"""Tune on development only. Refuse to overwrite a completed comparison."""
import argparse
import gc
import json
from pathlib import Path
from time import perf_counter
import warnings
import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits
from sentinelai.data import FEATURES,LABEL,fingerprint,model_inputs
from sentinelai.study import (DEVICE,ENRICHED,IDENTITY,RULES,TACTICS,CONTEXT,STUDY,RESULTS,
    build,configurations,folds_summary,full_metrics,probabilities,read_part,save,thresholds)
from sentinelai.training import chronological_folds,pipeline


def cv(family,params,cols,folds,frame):
    rows=[]
    for train,val in folds:
        start=perf_counter()
        assert frame.iloc[train].Timestamp.max()<frame.iloc[val].Timestamp.min()
        model=build(family,params,cols).fit(frame.iloc[train][cols],frame.iloc[train][LABEL])
        p=probabilities(model,frame.iloc[val],cols)
        rows.append(folds_summary(frame.iloc[val][LABEL],p)|{"seconds":perf_counter()-start})
        del model
    return dict(params=params,folds=rows,macro_f1=np.mean([r["macro_f1"] for r in rows]),
                sd=np.std([r["macro_f1"] for r in rows],ddof=1))


def characterize(f):
    stats={}
    for k in list(dict.fromkeys(FEATURES+ENRICHED+["detector_count",LABEL])):
        values=f[k].value_counts(dropna=False)
        info=dict(missing=int(f[k].isna().sum()),distinct=int(f[k].nunique()),mode_n=int(values.max()),
                  dominant_share=values.max()/len(f),singletons=int((values==1).sum()))
        if pd.api.types.is_numeric_dtype(f[k]):
            info.update(mean=f[k].mean(),sd=f[k].std(),p05=f[k].quantile(.05),
                        median=f[k].median(),p95=f[k].quantile(.95),maximum=f[k].max())
        if k in ["Category","EvidenceRole","EntityType",LABEL,"intake_evidence","intake_alerts"]:
            info["counts"]={str(a):int(b) for a,b in values.items()}
        stats[k]=info
    return stats


def ablation_design():
    sets={"original_seven":FEATURES,"six_without_count":[k for k in FEATURES if k!="intake_alerts"],
          "enriched":ENRICHED,"enriched_plus_count":ENRICHED+["intake_alerts"]}
    for name,excluded in [("detector",["DetectorId"]),("title",["AlertTitle"]),("both_rule_codes",RULES),
                           ("techniques",TACTICS),("user",IDENTITY),("device",DEVICE),("aggregates",CONTEXT),
                           ("clock",["utc_hour","utc_weekday"])]:
        sets["without_"+name]=[k for k in ENRICHED if k not in excluded]
    return sets


def tune(folder,out):
    models=folder/"models"
    models.mkdir(exist_ok=True)
    out.mkdir(exist_ok=True,parents=True)
    if (out/"lock.json").exists():raise ValueError("Already locked. Use a clean study directory to reproduce.")
    f,cal,policy,selection=[read_part(k,folder) for k in ("fit","calibrate","policy","selection")]
    for l,r in zip([f,cal,policy],[cal,policy,selection]):assert l.Timestamp.max()<r.Timestamp.min()
    folds=chronological_folds(f)
    summary={"fit_profile":characterize(f),"folds":[dict(train=len(a),validation=len(b),
         train_end=f.Timestamp.iloc[a[-1]].isoformat(),validation_start=f.Timestamp.iloc[b[0]].isoformat(),
         validation_end=f.Timestamp.iloc[b[-1]].isoformat()) for a,b in folds],"trials":{},"ablations":{}}
    grids=configurations()
    for name,params_list in grids.items():
        rows=[]
        for i,params in enumerate(params_list):
            start=perf_counter()
            checkpoint=models/f"cv-{name}-{i}.json"
            if checkpoint.exists():
                line=json.loads(checkpoint.read_text())
                assert line["params"]==params
            else:
                line=cv(name,params,ENRICHED,folds,f)
                save(checkpoint,line)
            rows.append(line)
            print(name,i,"OOF mean",round(line["macro_f1"],5),"wall",round(perf_counter()-start,2),flush=True)
            gc.collect()
        summary["trials"][name]=rows
    for name,cols in ablation_design().items():
        line=summary["trials"]["lgb"][0] if name=="enriched" else cv("lgb",grids["lgb"][0],cols,folds,f)
        summary["ablations"][name]=line|{"columns":cols}
        print("ablation",name,round(line["macro_f1"],5),flush=True)
    save(out/"search.json",summary)
    nominees={}
    for family in ["base",*grids]:
        start=perf_counter()
        if family=="base":
            params={"class_weight":"balanced","max_iter":1000,"random_state":42}
            inputs=FEATURES
            model=pipeline(LogisticRegression(**params)).fit(model_inputs(f),f[LABEL])
        else:
            params=max(summary["trials"][family],key=lambda x:x["macro_f1"])["params"]
            inputs=ENRICHED
            model=build(family,params).fit(f[inputs],f[LABEL])
        fit_time=perf_counter()-start
        cal_model=CalibratedClassifierCV(FrozenEstimator(model),method="sigmoid")
        cal_model.fit(model_inputs(cal) if inputs==FEATURES else cal[inputs],cal[LABEL])
        predictions=probabilities(cal_model,policy,inputs)
        cuts=thresholds(policy[LABEL],predictions)
        raw=probabilities(model,selection,inputs)
        calibrated=probabilities(cal_model,selection,inputs)
        selection_metrics=full_metrics(selection,calibrated,cuts)
        raw_metrics=folds_summary(selection[LABEL],raw)
        record=dict(params=params,inputs=inputs,raw=raw_metrics,selection=selection_metrics,
                    thresholds=cuts,fit_seconds=fit_time)
        target=models/(family+".joblib")
        joblib.dump(dict(pipeline=model,calibrated=cal_model,inputs=inputs,cuts=cuts),target,compress=3)
        record["digest"]=fingerprint(target)
        nominees[family]=record
        print("selection",family,round(selection_metrics["macro_f1"],5),flush=True)
    criteria=["macro_f1","tp_recall","precision100","brier","cost20"]
    table=pd.DataFrame({k:{key:nominees[k]["selection"][key] for key in criteria} for k in grids}).T
    ranks=table.copy()
    for key in criteria:ranks[key]=table[key].rank(method="average",ascending=key in ["brier","cost20"],pct=True)
    for k in table.index:nominees[k]["mean_fractional_rank"]=ranks.loc[k].mean()
    winner=min(grids,key=lambda k:(nominees[k]["mean_fractional_rank"],-nominees[k]["selection"]["macro_f1"]))
    # Capture the original immutable policy and comparison thresholds before opening the holdout.
    incumbent=joblib.load("models/champion.joblib")
    old_policy=pd.read_parquet("data/processed/policy.parquet")
    old_cuts=thresholds(old_policy[LABEL],probabilities(incumbent["calibrated"],old_policy,FEATURES))
    old_cuts["20"]=float(incumbent["threshold"])
    plan=Path("docs/research/PROTOCOL.md")
    save(out/"lock.json",dict(winner=winner,nominees=nominees,incumbent_cuts=old_cuts,
        frozen_digest=fingerprint(Path("models/champion.joblib")),protocol=fingerprint(plan),
        data=fingerprint(folder/"cohorts.json"),search=fingerprint(out/"search.json")))
    print("Locked nominee",winner,"before opening final evaluation",fingerprint(out/"lock.json"),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder",type=Path,default=STUDY)
    parser.add_argument("--out",type=Path,default=RESULTS)
    args=parser.parse_args()
    with threadpool_limits(limits=1,user_api="blas"):
        tune(args.folder,args.out)
