"""Apply locked development choices to one new incident holdout. No training or selection here."""
import argparse
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix
from sentinelai.data import CATEGORICAL,CLASSES,FEATURES,KEY,LABEL,fingerprint
from sentinelai.study import (RATIOS,STUDY,RESULTS,TP,folds_summary,full_metrics,policy,
                              probabilities,read_part,save)


def by_organization(df,p1,p2,repetitions=2000):
    """Paired nonparametric bootstrap. Sample organizations with replacement, keep all their rows."""
    org,names=pd.factorize(df.OrgId,sort=True)
    y=pd.Categorical(df[LABEL],categories=CLASSES).codes
    matrices=np.zeros((len(names),2,3,3),dtype=np.int64)
    for i,p in enumerate((p1,p2)):
        np.add.at(matrices,(org,i,y,p.argmax(1)),1)
    generator=np.random.default_rng(42)
    results=[]
    for _ in range(repetitions):
        tab=matrices[generator.integers(0,len(names),len(names))].sum(axis=0)
        scores=(2*np.diagonal(tab,axis1=1,axis2=2)/np.maximum(1,tab.sum(1)+tab.sum(2))).mean(axis=1)
        results.append(scores[0]-scores[1])
    return dict(groups=len(names),replicates=repetitions,unit="OrgId",
                ci95=np.quantile(results,[.025,.975]).tolist())


def segment(df,pr,cut):
    result=folds_summary(df[LABEL],pr)
    if len(df)<100:result["precision100"]=None
    op=policy(df[LABEL],pr[:,CLASSES.index(TP)],cut,20)
    return dict(n=len(df),prevalence=float((df[LABEL]==TP).mean()),**result,operational=op)


def stress(df,model,inputs,cut):
    generator=np.random.default_rng(42)
    cats=[col for col in inputs if col in CATEGORICAL or col in {"MitreTechniques","AlertTitle","DetectorId","OSFamily"}]
    masks={col:generator.random(len(df)) for col in cats}
    rows=[]
    for challenge in ["missing","unseen"]:
        for percent in (0,10,20,30,50):
            damaged=df.copy()
            for k in cats:
                damaged.loc[masks[k]<percent/100,k]=pd.NA if challenge=="missing" else "__never_observed__"
            pr=probabilities(model,damaged,inputs)
            rows.append(dict(change=challenge,percent=percent,**segment(df,pr,cut)))
    return rows


def breakdown(df,pr,cut,fit):
    # Calendar days retain ties. The first and last dates are partial days.
    days=df.Timestamp.dt.strftime("%Y-%m-%d")
    base_dist=fit.Category.value_counts(normalize=True)
    periods=[]
    for name,positions in df.groupby(days).indices.items():
        sub=df.iloc[positions]
        tv=base_dist.subtract(sub.Category.value_counts(normalize=True),fill_value=0).abs().sum()/2
        periods.append(dict(day=name,category_tv=tv,**segment(sub,pr[positions],cut)))
    support=df.DetectorId.map(fit.DetectorId.value_counts()).fillna(0).astype(int)
    groups=[]
    for label,mask in [("unseen",support==0),("1-14",support.between(1,14)),("15-199",support.between(15,199)),
                       ("200+",support>=200)]:
        if mask.any():
            groups.append(dict(group=label,**segment(df[mask],pr[mask.to_numpy()],cut)))
    assert sum(r["n"] for r in periods)==sum(r["n"] for r in groups)==len(df)
    return dict(days=periods,support=groups)


def evaluate(folder,out):
    lock_path=out/"lock.json"
    locked=json.loads(lock_path.read_text())
    if (out/"results.json").exists():raise ValueError("Results already exist. Use a fresh output directory.")
    champion=Path("models/champion.joblib")
    for f,expected in [(champion,locked["frozen_digest"]),(folder/"cohorts.json",locked["data"]),
                       (out/"search.json",locked["search"]),(Path("docs/research/PROTOCOL.md"),locked["protocol"])]:
        if fingerprint(f)!=expected:raise ValueError("Locked file changed: "+str(f))
    for name,entry in locked["nominees"].items():
        if fingerprint(folder/"models"/(name+".joblib"))!=entry["digest"]:raise ValueError("Model digest changed.")
    fit=read_part("fit",folder)
    test=read_part("unopened",folder)
    assert test.Timestamp.min()>read_part("selection",folder).Timestamp.max()
    for fname in ["base","pool","gate","calibration","policy"]:
        old=pd.read_parquet(Path("data/processed")/(fname+".parquet"))
        assert test[KEY].merge(old[KEY]).empty
    data={"selection_sha256":fingerprint(lock_path),"n":len(test),
          "labels":test[LABEL].value_counts().to_dict(),"models":{}}
    pred={}
    replay=pd.DataFrame({"actual":test[LABEL].astype(str)})
    for name in ["rf0",*locked["nominees"]]:
        if name=="rf0":
            bundle=joblib.load(champion)
            cols,cuts=FEATURES,locked["incumbent_cuts"]
        else:
            bundle=joblib.load(folder/"models"/(name+".joblib"))
            cols,cuts=bundle["inputs"],bundle["cuts"]
            assert cuts==locked["nominees"][name]["thresholds"]
        raw=probabilities(bundle["pipeline"],test,cols)
        pr=probabilities(bundle["calibrated"],test,cols)
        pred[name]=pr
        for i,label in enumerate(CLASSES):replay[f"{name}_{label}"]=pr[:,i]
        result=full_metrics(test,pr,cuts)
        result["raw"]=folds_summary(test[LABEL],raw)
        result["raw_confusion"]=confusion_matrix(test[LABEL],np.array(CLASSES)[raw.argmax(1)],labels=CLASSES).tolist()
        if name in ("rf0",locked["winner"]):
            result["drift"]=breakdown(test,pr,cuts["20"],fit)
            result["robustness"]=stress(test,bundle["calibrated"],cols,cuts["20"])
        data["models"][name]=result
        print(name,{k:result[k] for k in ("macro_f1","tp_recall","precision100","brier","cost20")},flush=True)
    winner=locked["winner"]
    proposed,incumbent=data["models"][winner],data["models"]["rf0"]
    data["nominee"]=winner
    data["contrasts"]={}
    for other in ("rf0","base"):
        data["contrasts"][other]=dict(delta=proposed["macro_f1"]-data["models"][other]["macro_f1"],
                                      **by_organization(test,pred[winner],pred[other]))
    data["requirements"]={
        "organization_interval_above_zero":data["contrasts"]["rf0"]["ci95"][0]>0,
        "recall_margin":proposed["tp_recall"]>=incumbent["tp_recall"]-.01,
        "top100":proposed["precision100"]>=incumbent["precision100"],
        "brier":proposed["brier"]<=incumbent["brier"],
        "cost20":proposed["cost20"]<=incumbent["cost20"],
        "schema":locked["nominees"][winner]["inputs"]==FEATURES}
    data["eligible"]=all(data["requirements"].values())
    replay.to_parquet(out/"holdout_scores.parquet",index=False)
    data["score_digest"]=fingerprint(out/"holdout_scores.parquet")
    save(out/"results.json",data)
    print("Research candidate vs incumbent",data["contrasts"],data["requirements"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder",type=Path,default=STUDY)
    parser.add_argument("--out",type=Path,default=RESULTS)
    args=parser.parse_args()
    evaluate(args.folder,args.out)
