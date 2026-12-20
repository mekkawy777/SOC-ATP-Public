"""Validate the current reviewed model card against the original artifact."""
import json
from pathlib import Path
from sentinelai.data import fingerprint
if __name__=="__main__":
    record=json.loads(Path("artifacts/study/champion.json").read_text())
    assert record["artifact_sha256"]==fingerprint(Path("models/champion.joblib"))
    assert record["artifact_sha256"] in Path("docs/model/MODEL_CARD.md").read_text()
    print("Model card matches the released champion.")
