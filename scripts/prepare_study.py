"""Build the independent cohort from GUIDE without publishing evidence or identifiers."""
from __future__ import annotations
import argparse
import collections
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd

from sentinelai.data import CATEGORICAL, CLASSES, COLUMNS, KEY, LABEL, fingerprint, snapshots

EXTRA = ["DetectorId", "AlertTitle", "MitreTechniques", "OSFamily", "OSVersion",
         "AccountSid", "AccountName", "DeviceId"]
FIELDS = COLUMNS + EXTRA
STARTS = [pd.Timestamp(t, tz="UTC") for t in
          ["2024-06-10", "2024-06-11", "2024-06-12", "2024-06-13 17:20:44"]]
PARTS = ["fit", "calibrate", "policy", "selection", "unopened"]


def buckets(frame):
    return pd.util.hash_pandas_object(frame[KEY].astype("string[python]"), index=False) % 1_000_000


def pieces(archive, member, columns):
    with ZipFile(archive) as z, z.open(member) as raw:
        yield from pd.read_csv(raw, chunksize=120_000, usecols=columns,
                               dtype={col: "string[python]" for col in columns})


def reduce_intake(chunk):
    """Grade is read only for target eligibility. Event-time attributes never use a later row."""
    core = snapshots(chunk)
    chunk = chunk.copy()
    chunk["Timestamp"] = pd.to_datetime(chunk["Timestamp"], utc=True, errors="coerce")
    first = chunk.merge(core[KEY+["Timestamp"]], on=KEY+["Timestamp"], validate="many_to_one")
    first = first.drop(columns=LABEL).drop_duplicates()
    by = first.groupby(KEY, sort=False)
    first["machine_present"] = first.EntityType.eq("Machine").astype(int)
    first["user_present"] = first.EntityType.eq("User").astype(int)
    first["impacted_user"] = (first.EntityType.eq("User") & first.EvidenceRole.eq("Impacted")).astype(int)
    first["ip_present"] = first.EntityType.eq("Ip").astype(int)
    first["impacted_machine"] = (first.EntityType.eq("Machine") & first.EvidenceRole.eq("Impacted")).astype(int)
    agg = by.agg(entity_types=("EntityType", "nunique"), role_count=("EvidenceRole", "nunique"),
                 detector_count=("DetectorId", "nunique"), user_present=("user_present", "max"),
                 machine_present=("machine_present", "max"), impacted_user=("impacted_user", "max"),
                 ip_present=("ip_present", "max"), impacted_machine=("impacted_machine", "max"))
    metadata = ["DetectorId", "AlertTitle", "MitreTechniques"]
    one = first.sort_values(["AlertId", *CATEGORICAL, *metadata]).drop_duplicates(KEY)
    machine = first[first.EntityType == "Machine"].sort_values(["AlertId", "OSFamily", "OSVersion"]).drop_duplicates(KEY)
    out = (core.merge(one[KEY+metadata], on=KEY, validate="one_to_one")
           .merge(agg, on=KEY, validate="one_to_one")
           .merge(machine[KEY+["OSFamily"]], on=KEY, how="left", validate="one_to_one"))
    out["technique_count"] = out.MitreTechniques.str.count(";").add(1).fillna(0).astype(int)
    return out, first


def main(archive, output):
    expected = json.loads(Path("artifacts/metrics.json").read_text())["archive_sha256"]
    if fingerprint(archive) != expected:
        raise ValueError("Expected the documented GUIDE v2 archive. No substitute is accepted.")
    output.mkdir(parents=True, exist_ok=True)
    if any(output.glob("*.parquet")):
        raise ValueError("Use a new working directory. Existing study files are read-only inputs.")
    external = set()
    for chunk in pieces(archive, "GUIDE_Test.csv", KEY):
        unique = chunk.dropna().drop_duplicates()
        external.update(unique.itertuples(index=False, name=None))
    print("Publisher test keys indexed without grades:",len(external),flush=True)
    evidence_rows = 0
    seen_external = 0
    rawstats = {field: collections.Counter() for field in EXTRA}
    missing = collections.Counter()
    frames = {k: [] for k in PARTS}
    with TemporaryDirectory(dir=output) as tmp:
        tmp = Path(tmp)
        for i, chunk in enumerate(pieces(archive,"GUIDE_Train.csv",FIELDS)):
            chunk = chunk.dropna(subset=KEY)
            h = buckets(chunk)
            keep = h.between(200000,600000,inclusive="left")
            chunk = chunk.loc[keep].copy()
            evidence_rows += len(chunk)
            for group, rows in chunk.groupby(h.loc[keep] % 12):
                rows.to_parquet(tmp/f"shard{group}-{i:03}.parquet",index=False)
            if i%12==0:print("Reading training member, chunk",i,flush=True)
        for group in range(12):
            d = pd.concat([pd.read_parquet(f) for f in sorted(tmp.glob(f"shard{group}-*.parquet"))], ignore_index=True)
            pairs = d[KEY].drop_duplicates()
            exclude = {p for p in pairs.itertuples(index=False,name=None) if p in external}
            seen_external += len(exclude)
            if exclude:
                d = d.loc[~pd.MultiIndex.from_frame(d[KEY]).isin(exclude)]
            parsed = pd.to_datetime(d.Timestamp,utc=True,errors="coerce")
            first = parsed.groupby([d[c] for c in KEY]).transform("min")
            hash_id = buckets(d)
            selected = ((hash_id<440000) & (first<STARTS[-1])) | ((hash_id>=440000) & (first>=STARTS[-1]))
            out, evidence = reduce_intake(d.loc[selected])
            profile=evidence.loc[evidence.Timestamp<STARTS[0]]
            for col in EXTRA:
                missing[col]+=int(profile[col].isna().sum())
                rawstats[col].update(profile[col].dropna())
            for idx, part in enumerate(PARTS):
                keep=pd.Series(True,index=out.index)
                if idx: keep &= out.Timestamp>=STARTS[idx-1]
                if idx<4: keep &= out.Timestamp<STARTS[idx]
                frames[part].append(out.loc[keep].copy())
            print("Aggregated shard",group+1,flush=True)
    details={}
    all_keys=set()
    for name,frameset in frames.items():
        d=pd.concat(frameset,ignore_index=True).sort_values(["Timestamp",*KEY]).reset_index(drop=True)
        distinct=set(d[KEY].itertuples(index=False,name=None))
        assert len(d)==len(distinct)>0 and not distinct.intersection(all_keys|external)
        lo,hi=(440000,600000) if name=="unopened" else (200000,440000)
        assert buckets(d).between(lo,hi,inclusive="left").all()
        all_keys.update(distinct)
        dest=output/f"{name}.parquet"
        d.to_parquet(dest,index=False)
        details[name]=dict(n=len(d),start=d.Timestamp.min().isoformat(),end=d.Timestamp.max().isoformat(),
                           keys_sha256=fingerprint_of_keys(d),sha256=fingerprint(dest))
        if name!="unopened":details[name]["labels"]=d[LABEL].value_counts().to_dict()
        print(name,details[name]["n"],details[name]["start"],details[name]["end"],flush=True)
    profile = {col: {"present":sum(c.values()),"missing":missing[col],"unique":len(c),
                     "dominant_count":c.most_common(1)[0][1]} for col,c in rawstats.items()}
    result=dict(archive_sha256=expected,publisher_keys_excluded=len(external),shared_keys_excluded=seen_external,
                rows_in_hash_bands=evidence_rows,parts=details,fit_evidence_profile=profile,overlap_keys=0)
    (output/"cohorts.json").write_text(json.dumps(result,indent=2)+"\n")


def fingerprint_of_keys(frame):
    import hashlib
    return hashlib.sha256(frame[KEY].to_csv(index=False).encode()).hexdigest()


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",type=Path,default=Path("data/raw/guide.zip"))
    parser.add_argument("--out",type=Path,default=Path("data/processed/study"))
    args=parser.parse_args()
    main(args.archive,args.out)
