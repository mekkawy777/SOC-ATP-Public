"""Create a common, label-independent evaluation cohort for the two archived models."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import numpy as np
import pandas as pd
from sentinelai.data import KEY, LABEL, CLASSES, fingerprint
from scripts.prepare_study import FIELDS, pieces, buckets, reduce_intake

CUT = pd.Timestamp("2024-06-13T17:23:50Z")
FIELDS = FIELDS + ["SuspicionLevel"]


def mode(d, field):
    counts = d.dropna(subset=[field]).groupby(KEY+[field]).size().rename("count").reset_index()
    return (counts.sort_values(KEY+["count",field], ascending=[True,True,False,True])
            .drop_duplicates(KEY).set_index(KEY)[field])


def alternate(raw, core):
    cols = KEY+["AlertId","Timestamp","Category","EntityType","EvidenceRole",
                "DetectorId","AlertTitle","SuspicionLevel","MitreTechniques"]
    d = raw[cols].copy()
    d.Timestamp = pd.to_datetime(d.Timestamp, utc=True, errors="coerce")
    d = d.merge(core[KEY+["Timestamp"]],on=KEY+["Timestamp"],validate="many_to_one").drop_duplicates()
    d["SuspicionLevel"] = d.SuspicionLevel.fillna("Missing")
    index=core.set_index(KEY).index
    ag=pd.DataFrame(index=index)
    for field in ["Category","EntityType","EvidenceRole","DetectorId","AlertTitle","SuspicionLevel"]:
        ag[field]=mode(d,field)
    by=d.groupby(KEY)
    ag["intake_evidence"]=by.size()
    ag["intake_entity_types"]=by.EntityType.nunique()
    tags=d[KEY].assign(tag=d.MitreTechniques.fillna("").str.split(";")).explode("tag")
    tags["tag"]=tags.tag.str.strip()
    ag["mitre_count"]=tags[tags.tag.ne("")].groupby(KEY).tag.nunique().reindex(index,fill_value=0)
    ag["has_mitre"]=ag.mitre_count.gt(0).astype(int)
    ag["utc_hour"]=core.set_index(KEY).utc_hour
    ag["utc_weekday"]=core.set_index(KEY).utc_weekday
    ag[LABEL]=core.set_index(KEY)[LABEL]
    return ag.reset_index()


def build(archive, ag, out):
    expected=json.loads(Path("artifacts/metrics.json").read_text())["archive_sha256"]
    assert fingerprint(archive)==expected
    out.mkdir(parents=True,exist_ok=False)
    excluded=set()
    paths=list(Path("data/processed").glob("intake-v1-*-0.08.parquet"))
    paths+=list(Path("data/processed/study").glob("*.parquet"))
    paths += [ag/"data/processed"/f"snapshots_{part}_23ea64ee_0.08.parquet" for part in ("train","test")]
    def keys(d):
        return set(d[KEY].astype(str).itertuples(index=False,name=None))
    for path in paths:
        excluded.update(keys(pd.read_parquet(path,columns=KEY)))
    for chunk in pieces(archive,"GUIDE_Test.csv",KEY):
        excluded.update(keys(chunk.dropna(subset=KEY)))
    core_parts,ag_parts=[],[]
    with TemporaryDirectory(dir=out) as temp:
        temp=Path(temp)
        for i,d in enumerate(pieces(archive,"GUIDE_Train.csv",FIELDS)):
            d=d.dropna(subset=KEY)
            h=buckets(d)
            keep=h.between(600000,700000,inclusive="left") & (h%100000>=8000)
            d=d.loc[keep].copy()
            for shard, rows in d.groupby(h.loc[keep]%8):
                rows.to_parquet(temp/f"{shard}-{i}.parquet",index=False)
        for shard in range(8):
            raw=pd.concat([pd.read_parquet(p) for p in temp.glob(f"{shard}-*.parquet")],ignore_index=True)
            mask=~pd.MultiIndex.from_frame(raw[KEY]).isin(excluded)
            raw=raw.loc[mask]
            ts=pd.to_datetime(raw.Timestamp,utc=True,errors="coerce")
            first=ts.groupby([raw[k] for k in KEY]).transform("min")
            raw=raw.loc[first>=CUT]
            core,_=reduce_intake(raw)
            alt=alternate(raw,core)
            core_parts.append(core)
            ag_parts.append(alt)
            print("Prepared shard",shard,"incidents",len(core),flush=True)
    core=pd.concat(core_parts,ignore_index=True).sort_values(["Timestamp",*KEY]).reset_index(drop=True)
    alt=pd.concat(ag_parts,ignore_index=True).set_index(KEY).loc[pd.MultiIndex.from_frame(core[KEY])].reset_index()
    assert not core.duplicated(KEY).any() and core[KEY].equals(alt[KEY])
    assert core[LABEL].equals(alt[LABEL]) and keys(core).isdisjoint(excluded)
    assert core.Timestamp.min()>=CUT
    core.to_parquet(out/"common_codex.parquet",index=False)
    alt.to_parquet(out/"common_antigravity.parquet",index=False)
    print("Common eligible cases",len(core), "labels",core[LABEL].value_counts().to_dict())
    print("Suspicion profile",pd.crosstab(alt.SuspicionLevel,alt[LABEL]).to_dict())
    print("Common seven-field mode differences",{k:int((core[k]!=alt[k]).sum()) for k in ["Category","EntityType","EvidenceRole","intake_evidence"]})
    report=dict(n=len(core), labels=core[LABEL].value_counts().to_dict(),
                start=core.Timestamp.min().isoformat(),end=core.Timestamp.max().isoformat(),
                excluded_keys=len(excluded),hash_band=[600000,700000],
                overlap=0, source_sha256=expected,
                suspicion_counts=pd.crosstab(alt.SuspicionLevel,alt[LABEL]).to_dict(),
                representation_differences={k:int((core[k]!=alt[k]).sum()) for k in ["Category","EntityType","EvidenceRole","intake_evidence"]},
                files={p.name:fingerprint(p) for p in out.glob("*.parquet")})
    (out/"cohort.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--antigravity",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    build(a.archive,a.antigravity,a.out)
