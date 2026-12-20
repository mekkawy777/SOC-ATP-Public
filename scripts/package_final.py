"""Assemble one relocatable release from a reviewed source manifest and licensed data."""
from __future__ import annotations
import argparse
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path, PurePosixPath
import stat
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED
from sentinelai.inference import REQUIRED

ROOT=Path(__file__).resolve().parents[1]
EXCLUDED={"scripts/extract_brief.swift"}
RESEARCH_FILES=("champion.json","cohorts.json","diagnostics.json","holdout_scores.parquet","learning.json",
                "lifecycle.json","lock.json","results.json","search.json","merge.json","merge_scores.parquet")

def make(output,source_manifest,samples,antigravity,common,inter_license):
    seen={}
    def member(z,name,data,executable=False):
        p=PurePosixPath(name)
        assert p.parts[0]=="SOC-ATP" and ".." not in p.parts and name not in seen
        info=__import__("zipfile").ZipInfo(name,date_time=(2026,12,20,0,0,0))
        info.create_system=3
        info.external_attr=(stat.S_IFREG|(0o755 if executable else 0o644))<<16
        z.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=6)
        seen[name]=sha256(data).hexdigest()
    def add(z,p,target):
        assert p.is_file() and not p.is_symlink(),p
        member(z,"SOC-ATP/"+target,p.read_bytes(),p.suffix in (".sh",".command"))
    def app(z,rel):add(z,ROOT/rel,"Application/"+str(rel))
    with ZipFile(output,"x") as z:
        member(z,"SOC-ATP/README.md",("# SOC-ATP v1.1.0\n\nOpen [Application/README.md](Application/README.md) for native startup and the release overview. "
              "Academic deliverables are in [Application/docs/submission](Application/docs/submission/), "
              "and executed notebooks in [Application/notebooks](Application/notebooks/). "
              "Demo_Data contains ready-to-upload historical incident samples and separate reference labels. "
              "Research contains the isolated recovered-model comparison. License texts are in Licenses.\n").encode())
        for name in sorted(source_manifest.read_text().splitlines()):
            if name in EXCLUDED:continue
            app(z,Path(name))
        for path in (ROOT/"artifacts").iterdir():
            if path.suffix in (".json",".csv"):app(z,path.relative_to(ROOT))
        for name in RESEARCH_FILES:app(z,Path("artifacts/study")/name)
        app(z,Path("models/champion.joblib"))
        for p in sorted((ROOT/"data/processed").glob("*.parquet")):app(z,p.relative_to(ROOT))
        for p in sorted((ROOT/"data/processed/study").glob("*.parquet")):app(z,p.relative_to(ROOT))
        app(z,Path("data/processed/study/cohorts.json"))
        for name in ("base","lr","rf","lgb","cat"):app(z,Path("data/processed/study/models")/(name+".joblib"))
        for name in ("common_codex.parquet","common_antigravity.parquet","cohort.json","ag_scores.parquet","ag_metadata.json"):
            add(z,common/name,"Research/Common_Cohort/"+name)
        for name in ("models/champion.joblib","data/processed/test.parquet",
                     "data/processed/snapshots_train_23ea64ee_0.08.parquet",
                     "data/processed/snapshots_test_23ea64ee_0.08.parquet"):
            add(z,antigravity/name,"Research/Antigravity_Reference/"+name)
        metric=json.loads((antigravity/"artifacts/metrics.json").read_text())
        member(z,"SOC-ATP/Research/Antigravity_Reference/artifacts/metrics.json",
               (json.dumps({"champion_calibrated_test":metric["champion_calibrated_test"]},indent=2)+"\n").encode())
        member(z,"SOC-ATP/Research/README.md",("""# Cross-implementation research

Use the main Application environment for the Codex and archived research models. The Antigravity model requires a separate Python 3.12 environment with Application/requirements-antigravity.txt. From Application, with the separate interpreter, execute scripts/score_antigravity.py with --root ../Research/Antigravity_Reference, --cohort ../Research/Common_Cohort/common_antigravity.parquet, and --output in a fresh scratch directory. The included sample files supply exact exclusion keys if the original GUIDE v2 archive is available for scripts/prepare_merge.py. See the Application/docs/research/MERGE_PROTOCOL.md and IMPLEMENTATION_MERGE.md for limitations.

The Research directories are never connected to the live review worker. Keep the original protected deployment model and evaluation files separate.
""").encode())
        add(z,samples/"LICENSE-CDLA-Permissive-2.0.txt","Licenses/CDLA-Permissive-2.0.txt")
        add(z,inter_license,"Licenses/Inter.txt")
        for size,nm in [(100,"01_Small_Business_500"),(500,"01_Small_Business_500"),(1000,"02_Daily_SOC_1000"),
                        (5000,"03_Enterprise_SOC_5000"),(8500,"04_High_Alert_Volume_8500"),(20000,"05_Stress_Test_20000")]:
            with (samples/(nm+".csv")).open(newline="",encoding="utf-8-sig") as src:
                rd=csv.DictReader(src); rows=list(rd)[:size]
            assert len(rows)==size and set(rd.fieldnames)==set(REQUIRED)
            key=lambda r:(r["OrgId"],r["IncidentId"])
            keys={key(r) for r in rows}
            assert len(keys)==size
            with (samples/"Ground_Truth"/(nm+"_Answer.csv")).open(newline="",encoding="utf-8-sig") as src:
                labels=csv.DictReader(src);answers=[r for r in labels if key(r) in keys]
            assert len(answers)==size and {key(r) for r in answers}==keys and "ActualGrade" in labels.fieldnames
            def csvtext(data,columns):
                io=StringIO(newline="")
                writer=csv.DictWriter(io,columns,lineterminator="\n");writer.writeheader();writer.writerows(data);return io.getvalue().encode()
            member(z,f"SOC-ATP/Demo_Data/GUIDE_{size}.csv",csvtext(rows,REQUIRED))
            member(z,f"SOC-ATP/Demo_Data/Reference/GUIDE_{size}_Labels.csv",csvtext(answers,labels.fieldnames))
        member(z,"SOC-ATP/Demo_Data/README.md",("""# Held-out GUIDE workloads

Upload one CSV at a time. The 100-record file is a subset of the 500-record file. The five larger workloads are mutually disjoint publisher-test samples. Ground-truth label files match the upload keys; keep them separate from live training.

The main dashboard accepts up to 20,000 rows and chunks into 500-record API requests. Streamlit supports 10,000 rows, so use smaller files there. Verify results against Reference/ and keep test incidents outside the live development pool.
""").encode())
        sums="".join(f"{digest}  {name.removeprefix('SOC-ATP/')}\n" for name,digest in sorted(seen.items()))
        member(z,"SOC-ATP/SHA256SUMS.txt",sums.encode())
    with ZipFile(output) as z:
        assert z.testzip() is None and len(z.namelist())==len(seen)
        assert all(sha256(z.read(name)).hexdigest()==digest for name,digest in seen.items())
    print(f"Verified {len(seen)} entries; SHA-256 {sha256(output.read_bytes()).hexdigest()}")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for argument in ("output","source-manifest","samples","antigravity","common","inter-license"):
        p.add_argument("--"+argument,type=Path,required=True)
    a=p.parse_args()
    make(a.output,a.source_manifest,a.samples,a.antigravity,a.common,a.inter_license)
