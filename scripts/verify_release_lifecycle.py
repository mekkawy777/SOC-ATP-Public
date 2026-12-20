"""Exercise real isolated review, eligibility, denial, promotion and rollback against saved pool labels."""
import json
import os
from pathlib import Path
import secrets
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch
import pandas as pd
from fastapi.testclient import TestClient
from cloud.api.main import app
from cloud.api.training_queue import run_one
from sentinelai.active_learning import development_partitions
from sentinelai.data import KEY, fingerprint, temporal_split
from sentinelai.feedback import history,record
from sentinelai.study import save,RESULTS


def main():
    cache=next(Path("data/processed").glob("intake-v1-*-0.08.parquet"))
    _,oracle,_=development_partitions(temporal_split(pd.read_parquet(cache))[0])
    public_pool=pd.read_parquet("data/processed/pool.parquet")
    assert oracle[KEY].equals(public_pool[KEY])
    before=fingerprint(Path("models/champion.joblib"))
    rows=[]
    with TemporaryDirectory() as td:
        state=Path(td)
        (state/"models").mkdir()
        (state/"development").mkdir()
        shutil.copyfile("models/champion.joblib",state/"models/champion.joblib")
        for name in ("base","pool","gate","calibration","policy"):
            shutil.copyfile(f"data/processed/{name}.parquet",state/"development"/f"{name}.parquet")
        credential=secrets.token_urlsafe(32)
        settings={"SENTINELAI_ADMIN_TOKEN":credential,"SENTINELAI_STATE_DIR":td,"SENTINELAI_ENABLE_TRAINING":"1"}
        hdr={"Authorization":f"Bearer {credential}"}
        db=state/"development_reviews.sqlite"
        with patch.dict(os.environ,settings):
            for count in (1,15,50,200,400,1000):
                with TestClient(app) as api:
                    assert api.get("/admin/registry").status_code==401
                    assert api.get("/admin/registry",headers=hdr).json()["active"]["version"]=="initial"
                    for j in range(len(history(db)),count):
                        row=oracle.iloc[j]
                        if j<15:
                            response=api.post("/admin/development/review",headers=hdr,json=dict(
                                organization=str(row.OrgId),incident=str(row.IncidentId),label=row.IncidentGrade,
                                analyst="Isolated study replay"))
                            assert response.status_code==200,response.status_code
                        else:
                            record(db,public_pool.iloc[j],row.IncidentGrade,"Isolated study replay","","Reviewed","initial")
                    assert len(history(db))==count
                    assert api.post("/admin/training",headers=hdr).status_code==202
                    assert api.post("/admin/training",headers=hdr).status_code==409
                    result=run_one(state)
                    assert result["status"]=="complete" and run_one(state)==result
                    version=result["candidate_version"]
                    meta=json.loads((state/f"models/{version}.json").read_text())
                    assert meta["approved_labels"]==count
                    route=f"/admin/registry/{version}/promote"
                    assert api.post(route).status_code==401
                    promoted=api.post(route,headers=hdr)
                    assert promoted.status_code==(200 if result["eligible"] else 409)
                    assert api.get("/model").json()["version"]==(version if result["eligible"] else "initial")
                with TestClient(app) as restarted:
                    assert restarted.get("/model").json()["version"]==(version if result["eligible"] else "initial")
                    if result["eligible"]:
                        assert restarted.post(route,headers=hdr).status_code==409
                        assert restarted.post("/admin/registry/rollback",headers=hdr).status_code==200
                    assert restarted.get("/model").json()["version"]=="initial"
                    assert restarted.post("/admin/registry/rollback",headers=hdr).status_code==409
                    assert len(history(db))==count
                    assert fingerprint(state/"models/champion.joblib")==before
                rows.append({k:meta[k] for k in ("approved_labels","candidate","incumbent","eligible","gate_basis")} |
                            dict(promotion_http=promoted.status_code,rollback=bool(result["eligible"]),persisted=True))
                print(count,"eligible",result["eligible"],"HTTP",promoted.status_code,flush=True)
    assert fingerprint(Path("models/champion.joblib"))==before
    save(RESULTS/"lifecycle.json",dict(starts="Independent candidates vs initial model, increasing chronological development labels",
         label_source="Simulated replay of GUIDE training pool. First 15 via protected API, remainder via the same SQLite writer.",
         attempts=rows,unauthorized_denied=True,duplicate_jobs_rejected=True,initial_restored=True))


if __name__=="__main__":
    main()
