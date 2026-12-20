from io import StringIO
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sentinelai.data import CLASSES, FEATURES, KEY, LABEL, model_inputs
from sentinelai.active_learning import train_candidate
from sentinelai.inference import REQUIRED,read_intake
from sentinelai.study import (ENRICHED, RATIOS, Normalize, choose, full_metrics, policy,
                              thresholds)
from sentinelai.training import chronological_folds


def make_intake(**extra):
    row=dict(OrgId="01",IncidentId="003",AlertId="05",Timestamp="2024-06-03T11:00:00+01:00",
             Category="InitialAccess",EntityType="User",EvidenceRole="Impacted",
             intake_evidence=2,intake_alerts=1,utc_hour=10,utc_weekday=0)|extra
    return pd.DataFrame([row]).to_csv(index=False).encode()


def test_time_and_schema_protect_model():
    f=read_intake(make_intake(DetectorId="0",AlertTitle="Title",ActionGrouped="ignored"))
    assert f.columns.tolist()==REQUIRED and model_inputs(f).columns.tolist()==FEATURES
    assert int(f.Timestamp.dt.hour.iloc[0])==10 and f.IncidentId.item()=="003"
    assert not set(KEY+["AlertId","AccountSid","DeviceId","AccountName",LABEL,"LastVerdict","ActionGrouped"]) & set(ENRICHED)
    with pytest.raises(ValueError):Normalize(["OrgId"]).fit(f)


@pytest.mark.parametrize("bad",[{"utc_hour":11},{"utc_weekday":1},{"intake_alerts":3},
       {"intake_evidence":2.2},{"IncidentGrade":"TruePositive"},{"ActualGrade":"TruePositive"},
       {"OrgId":"   "},{"AlertId":"a"*121},{"Timestamp":"tomorrow"},{"intake_evidence":100001}])
def test_invalid_inference_records(bad):
    with pytest.raises(ValueError):read_intake(make_intake(**bad))


def test_reject_ambiguous_header_and_shifted_fields():
    good=make_intake()
    for content in (good.replace(b"OrgId,",b"OrgId,OrgId,"),good.replace(b"01,",b"01,x,",1),
                    good.replace(b"InitialAccess",b"Initial\x00Access")):
        with pytest.raises(ValueError):read_intake(content)


def test_cost_selection_respects_ties_and_all_reviewed():
    s=np.array([.1,.2,.2,.9,.9])
    y=np.array(["FalsePositive","TruePositive","FalsePositive","TruePositive","BenignPositive"])
    for ratio in RATIOS:
        cut=choose(y,s,ratio)
        result=policy(y,s,cut,ratio)
        options=[policy(y,s,c,ratio) for c in [0,*np.unique(s),1.00001]]
        assert result["cost"]==min(p["cost"] for p in options)
        assert result["reviewed"]+result["deferred"]==len(y)
        assert result["surfaced"]+result["missed"]==2
        assert result["hours"]+result["deferred_hours"]==pytest.approx(len(y)/12)
        assert result["cost"]==result["reviewed"]+ratio*result["missed"]
    assert choose(["TruePositive","TruePositive"],[0,0],500)==0
    assert choose(["BenignPositive","FalsePositive"],[1,1],20)>1


def test_priority_is_a_distinct_decision():
    y=list(CLASSES)*2
    p=np.array([[.5,.3,.2],[.2,.77,.03],[.51,.3,.19]]*2)
    report=full_metrics(pd.DataFrame({LABEL:y}),p,{str(k):.1 for k in RATIOS})
    assert report["tp_recall"]==0
    assert report["policies"][1]["binary"]==[[2,2],[0,2]]
    assert report["policies"][1]["recall"]==1
    assert sum(row["n"] for row in report["reliability"])==6


def test_development_rejects_overlapping_or_misordered_partitions():
    def stage(i):
        return pd.DataFrame({"OrgId":["1"],"IncidentId":[str(i)],"Timestamp":[pd.Timestamp("2024-06-01")+pd.Timedelta(days=i)]})
    parts=[stage(i) for i in range(5)]
    parts[2]["IncidentId"]="0"
    with pytest.raises(ValueError,match="overlaps"):
        train_candidate(None,{},*parts,reviews=[])
    parts[2]=stage(1)
    with pytest.raises(ValueError,match="chronological"):
        train_candidate(None,{},*parts,reviews=[])


def test_chronological_folds_are_strict():
    d=pd.DataFrame({"Timestamp":pd.date_range("2024-06-01",periods=17).repeat(3)})
    folds=chronological_folds(d)
    assert len(folds)==3
    for train,val in folds:assert d.Timestamp.iloc[train].max()<d.Timestamp.iloc[val].min()
    with pytest.raises(ValueError):chronological_folds(d.iloc[::-1])


def test_unsorted_validation_matches_exhaustive_search():
    rng=np.random.default_rng(116)
    for n in (2,11,19,61):
        for _ in range(7):
            y=rng.choice(CLASSES,n)
            s=rng.integers(0,19,n)/18
            cuts=[]
            for ratio in RATIOS:
                cut=choose(y,s,ratio)
                positive=y=="TruePositive"
                def cost(threshold):
                    return (s>=threshold).sum()+ratio*(positive & (s<threshold)).sum()
                brute=min([0.,*np.unique(s),np.nextafter(1.,2.)],key=cost)
                assert cut==brute
                permutation=rng.permutation(n)
                assert choose(y[permutation],s[permutation],ratio)==brute
                cuts.append(cut)
            assert all(a>=b for a,b in zip(cuts,cuts[1:]))
