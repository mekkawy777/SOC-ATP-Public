"""Paired, independently seeded acquisition trajectories on the original development split."""
import argparse
import hashlib
import json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from scipy.stats import t
from sklearn.base import clone
from sentinelai.active_learning import development_partitions, entropy, metrics
from sentinelai.data import FEATURES, LABEL, KEY, temporal_split


def digest(ids):
    return hashlib.sha256(np.asarray(ids,dtype="<i8").tobytes()).hexdigest()


def simulate(template,base,pool,gate,repeats=12,start=4000,step=100,rounds=4):
    if len(pool)<step*rounds or start>len(base) or repeats<2:
        raise ValueError("Insufficient pool, starting rows or paired repeats.")
    if pd.concat([d[KEY] for d in (base,pool,gate)]).duplicated().any():
        raise ValueError("A development key appears twice.")
    assert base.Timestamp.max()<pool.Timestamp.min()<=pool.Timestamp.max()<gate.Timestamp.min()
    output=[]
    for number,seed in enumerate(np.random.SeedSequence(42).spawn(repeats)):
        sample_seed,model_seed,query_seed=[int(s.generate_state(1)[0]) for s in seed.spawn(3)]
        rng=np.random.default_rng(query_seed)
        start_rows=np.random.default_rng(sample_seed).choice(len(base),start,replace=False)
        initial=base.iloc[start_rows].copy()
        init_hash=digest(start_rows)
        def fit(data):
            return clone(template).set_params(classifier__random_state=model_seed).fit(data[FEATURES],data[LABEL])
        initial_model=fit(initial)
        for strategy in ("entropy","random"):
            learned=initial.copy()
            model=initial_model
            available=pool[FEATURES].copy()
            picked=[]
            for r in range(rounds+1):
                if r:
                    if strategy=="entropy":
                        ids=available.index[np.argsort(-entropy(model.predict_proba(available)),kind="stable")[:step]]
                    else:
                        ids=rng.choice(available.index,size=step,replace=False)
                    picked.extend(list(ids))
                    assert len(picked)==len(set(picked))==r*step
                    # The oracle discloses labels only after both query rules have picked keys.
                    learned=pd.concat([learned,pool.loc[ids]],ignore_index=True)
                    available=available.drop(ids)
                    model=fit(learned)
                output.append(dict(pair=number+1,initial_sha256=init_hash,selection_sha256=digest(picked),
                                   strategy=strategy,added=r*step,sample_seed=sample_seed,
                                   model_seed=model_seed,query_seed=query_seed,**metrics(model,gate)))
        print("Pair",number+1,"of",repeats,flush=True)
    df=pd.DataFrame(output)
    assert df.initial_sha256.nunique()==df.model_seed.nunique()==repeats
    assert df.groupby(["pair","added"]).size().eq(2).all()
    summary=[]
    for budget,rows in df.groupby("added"):
        line={"added":int(budget)}
        for field in ("macro_f1","tp_recall"):
            paired=rows.pivot(index="pair",columns="strategy",values=field)
            delta=paired.entropy-paired.random
            half=t.ppf(.975,repeats-1)*float(delta.std(ddof=1))/np.sqrt(repeats)
            line[field]={s:dict(mean=paired[s].mean(),sd=paired[s].std(ddof=1)) for s in ("entropy","random")}
            line[field].update(delta=delta.mean(),delta_sd=delta.std(ddof=1),wins=int((delta>0).sum()),
                               paired_ci95=[delta.mean()-half,delta.mean()+half])
        summary.append(line)
    return dict(repetitions=repeats,seed=42,start=start,pool=len(pool),gate=len(gate),step=step,
                label_source="Simulated oracle using the original development pool only",
                learner="Random Forest, uncalibrated classification",summary=summary,runs=output)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache",type=Path,default=None)
    parser.add_argument("--out",type=Path,default=Path("artifacts/study/learning.json"))
    args=parser.parse_args()
    cache=args.cache or next(Path("data/processed").glob("intake-v1-*-0.08.parquet"))
    base,pool,gate=development_partitions(temporal_split(pd.read_parquet(cache))[0])
    assert pd.read_parquet("data/processed/pool.parquet")[KEY].equals(pool[KEY])
    results=simulate(joblib.load("models/champion.joblib")["pipeline"],base,pool,gate)
    args.out.parent.mkdir(exist_ok=True,parents=True)
    args.out.write_text(json.dumps(results,indent=2,allow_nan=False)+"\n")
    print(results["summary"][-1])


if __name__=="__main__":
    main()
