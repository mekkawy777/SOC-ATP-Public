"""Compare uncertainty and random strategies with a simulated label oracle."""
import argparse
import json
from pathlib import Path

import joblib
import pandas as pd

from sentinelai.active_learning import development_partitions, experiment
from sentinelai.data import temporal_split


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots", type=Path)
    args = parser.parse_args()
    train, _, _ = temporal_split(pd.read_parquet(args.snapshots))
    base, pool, validation = development_partitions(train)
    template = joblib.load("models/champion.joblib")["pipeline"]
    rows = experiment(template, base, pool, validation)
    Path("artifacts/active_learning.json").write_text(json.dumps({
        "label_source": "Simulated analyst oracle using hidden GUIDE development-pool labels",
        "base": len(base), "pool": len(pool), "evaluation": len(validation),
        "rounds": rows,
    }, indent=2))


if __name__ == "__main__":
    main()
