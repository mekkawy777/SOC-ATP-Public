"""Frozen definitions for the independent study. No training or holdout access on import."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, ClassifierMixin, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (auc, average_precision_score, confusion_matrix,
                             f1_score, precision_recall_curve, recall_score)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from .data import CATEGORICAL, CLASSES, FEATURES, KEY, LABEL, fingerprint, model_inputs
from .evaluation import TP, measure

RATIOS = (5, 20, 50, 100, 500)
RULES = ["DetectorId", "AlertTitle"]
TACTICS = ["MitreTechniques", "technique_count"]
IDENTITY = ["user_present", "impacted_user"]
DEVICE = ["machine_present", "impacted_machine", "OSFamily"]
CONTEXT = ["entity_types", "role_count", "ip_present"]
ENRICHED = [k for k in FEATURES if k!="intake_alerts"] + RULES + TACTICS + IDENTITY + DEVICE + CONTEXT
CATS = CATEGORICAL + RULES + ["MitreTechniques", "OSFamily"]
STUDY = Path("data/processed/study")
RESULTS = Path("artifacts/study")
NAMES = {"base":"Original logistic specification", "rf0":"Frozen Random Forest",
         "lr":"Logistic Regression", "rf":"Random Forest", "lgb":"LightGBM", "cat":"CatBoost"}


def save(path, value):
    def plain(obj):
        if isinstance(obj,np.generic):return obj.item()
        if isinstance(obj,np.ndarray):return obj.tolist()
        raise TypeError(type(obj))
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value,indent=2,default=plain,allow_nan=False)+"\n")
    tmp.replace(path)


def read_part(name,folder=STUDY):
    path=folder/f"{name}.parquet"
    meta=json.loads((folder/"cohorts.json").read_text())["parts"][name]
    if fingerprint(path)!=meta["sha256"]:raise ValueError("Changed study data: "+name)
    df=pd.read_parquet(path)
    assert df.Timestamp.is_monotonic_increasing and not df.duplicated(KEY).any()
    return df


class Normalize(TransformerMixin,BaseEstimator):
    """Only retain the specified intake variables. Codes are nominal, never ordinal."""
    def __init__(self,columns):
        self.columns=columns

    def fit(self,X,y=None):
        if set(self.columns)-set(ENRICHED+FEATURES) or not set(self.columns).issubset(X.columns):
            raise ValueError("Missing or prohibited model feature.")
        self.feature_names_in_=np.array(self.columns,dtype=object)
        self.n_features_in_=len(self.columns)
        return self

    def transform(self,X):
        result=X[self.columns].copy()
        for k in self.columns:
            if k in CATS:
                result[k]=result[k].astype("string").fillna("__missing__").astype(object)
            else:
                result[k]=pd.to_numeric(result[k],errors="raise").astype(float)
        return result


class NominalBoost(ClassifierMixin,BaseEstimator):
    """sklearn-compatible CatBoost adapter, using native category handling."""
    def __init__(self,params=None):
        self.params=params

    def fit(self,X,y):
        from catboost import CatBoostClassifier
        self.model_=CatBoostClassifier(random_seed=42,loss_function="MultiClass",allow_writing_files=False,
            thread_count=3,verbose=False,**self.params)
        self.model_.fit(X,np.asarray(y,dtype=str),cat_features=[c for c in X if c in CATS])
        self.classes_=np.asarray(self.model_.classes_)
        self.n_features_in_=X.shape[1]
        return self

    def predict_proba(self,X):
        return self.model_.predict_proba(X,thread_count=3)

    def predict(self,X):
        return self.classes_[np.argmax(self.predict_proba(X),axis=1)]


def build(family,params,columns=None):
    cols=list(ENRICHED if columns is None else columns)
    steps=[("normalize",Normalize(cols))]
    if family=="cat":
        estimator=NominalBoost(params)
    else:
        cat=[k for k in cols if k in CATS]
        cont=[k for k in cols if k not in CATS]
        mapping=ColumnTransformer([
            ("category",OneHotEncoder(min_frequency=15,handle_unknown="infrequent_if_exist"),cat),
            ("number",StandardScaler(),cont)],sparse_threshold=1.0)
        steps.append(("encode",mapping))
        if family=="lr":
            estimator=LogisticRegression(max_iter=1500,random_state=42,**params)
        elif family=="rf":
            estimator=RandomForestClassifier(random_state=42,n_jobs=3,**params)
        elif family=="lgb":
            from lightgbm import LGBMClassifier
            estimator=LGBMClassifier(random_state=42,n_jobs=3,verbosity=-1,deterministic=True,
                                     force_col_wise=True,**params)
        else:raise ValueError(family)
    return Pipeline(steps+[("classifier",estimator)])


def configurations():
    """Prespecified joint profiles, not an exhaustive Cartesian search."""
    return {
        "lr":[dict(C=c,class_weight=w) for c in (.05,.5,5,20) for w in (None,"balanced")],
        "rf":[dict(n_estimators=n,max_depth=d,min_samples_leaf=l,max_features=mf,class_weight=w)
              for n,d,l,mf in [(100,18,5,"sqrt"),(180,32,2,"sqrt"),(140,24,6,.08)]
              for w in (None,"balanced_subsample")],
        "lgb":[dict(n_estimators=n,num_leaves=nl,max_depth=d,learning_rate=lr,reg_lambda=l,
                    min_child_samples=mc,class_weight=w)
               for n,nl,d,lr,l,mc in [(140,15,6,.08,2,25),(220,31,9,.05,5,20),
                                      (250,47,12,.04,1,25),(180,23,8,.09,10,45)]
               for w in (None,"balanced")],
        "cat":[dict(iterations=n,depth=d,learning_rate=lr,l2_leaf_reg=l,auto_class_weights=w)
               for n,d,lr,l in [(120,5,.12,3),(210,7,.08,6),(160,6,.10,12)]
               for w in ("None","Balanced")],
    }


def folds_summary(y,probs):
    actual=np.asarray(y)
    pred=np.asarray(CLASSES)[probs.argmax(1)]
    positive=actual==TP
    scores=probs[:,CLASSES.index(TP)]
    return dict(macro_f1=f1_score(actual,pred,labels=CLASSES,average="macro",zero_division=0),
                tp_recall=recall_score(positive,pred==TP,zero_division=0),
                precision100=positive[np.argsort(-scores,kind="stable")[:100]].mean(),
                brier=np.mean((scores-positive)**2))


def probabilities(model,df,inputs):
    order=list(model.classes_)
    pr=model.predict_proba(model_inputs(df) if inputs==FEATURES else df[inputs])
    pr=pr[:,[order.index(c) for c in CLASSES]]
    if not np.all(np.isfinite(pr)) or not np.allclose(pr.sum(1),1):raise ValueError("Invalid probability vector.")
    return pr


def choose(y,scores,ratio):
    """Exact empirical risk over unique policy scores. Keep whole ties together."""
    y=np.asarray(y)==TP
    s=np.asarray(scores,dtype=float)
    if len(s)!=len(y) or not len(s) or not np.isfinite(s).all() or np.any((s<0)|(s>1)) or ratio<=0:
        raise ValueError("Invalid policy selection input.")
    order=np.argsort(s,kind="stable")
    thresholds,below=np.unique(s[order],return_index=True)
    thresholds[0]=0.
    thresholds=np.append(thresholds,np.nextafter(1.,2.))
    below=np.append(below,len(s))
    cost=(len(s)-below)+ratio*np.r_[0,np.cumsum(y[order])][below]
    return float(thresholds[cost.argmin()])


def policy(y,scores,threshold,ratio):
    positive=np.asarray(y)==TP
    review=np.asarray(scores)>=threshold
    tn,fp,fn,tp=map(int,confusion_matrix(positive,review,labels=[False,True]).ravel())
    n=len(positive)
    return dict(ratio=ratio,threshold=float(threshold),reviewed=tp+fp,deferred=tn+fn,
                surfaced=tp,missed=fn,non_tp_reviewed=fp,non_tp_deferred=tn,binary=[[tn,fp],[fn,tp]],
                recall=tp/(tp+fn) if tp+fn else None,precision=tp/(tp+fp) if tp+fp else None,
                hours=(fp+tp)/12,deferred_hours=(tn+fn)/12,cost=tp+fp+ratio*fn,
                review_all_cost=n,review_all_hours=n/12,delta_vs_all=tp+fp+ratio*fn-n)


def thresholds(y,pr):
    s=pr[:,CLASSES.index(TP)]
    cuts={str(ratio):choose(y,s,ratio) for ratio in RATIOS}
    if np.any(np.diff(list(cuts.values())) > 0):
        raise ValueError("Cost-optimal thresholds must be non-increasing with the miss penalty.")
    return cuts


def full_metrics(df,pr,cuts):
    y=df[LABEL].to_numpy()
    result=measure(y,pr,CLASSES,cutoffs=(25,50,100,500,1000))
    result.update(folds_summary(y,pr))
    result["weighted_f1"]=result["classification"]["weighted avg"]["f1-score"]
    result["pr"]={}
    for i,label in enumerate(CLASSES):
        p,r,_=precision_recall_curve(y==label,pr[:,i])
        result["pr"][label]=dict(average_precision=average_precision_score(y==label,pr[:,i]),
                                  pr_auc=auc(r,p))
    s=pr[:,CLASSES.index(TP)]
    result["multiclass_brier"]=np.mean(np.sum((pr-(y[:,None]==np.array(CLASSES)))**2,axis=1))
    result["reliability"]=[]
    bins=np.minimum((s*10).astype(int),9)
    for i in range(10):
        inside=bins==i
        if inside.any():result["reliability"].append(dict(bin=i,n=int(inside.sum()),mean=s[inside].mean(),
                                                      observed=(y[inside]==TP).mean()))
    result["ece10"]=sum(k["n"]*abs(k["mean"]-k["observed"]) for k in result["reliability"])/len(df)
    result["policies"]=[policy(y,s,cuts[str(r)],r) for r in RATIOS]
    result["cost20"]=result["policies"][RATIOS.index(20)]["cost"]
    result["n"]=len(df)
    return result
