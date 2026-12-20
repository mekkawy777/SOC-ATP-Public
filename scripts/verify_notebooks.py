"""Run every release notebook in its own fresh kernel without changing research artifacts."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]


def frozen():
    paths = [ROOT/"models/champion.joblib", *sorted((ROOT/"artifacts/study").glob("*")),
             *sorted((ROOT/"data/processed/study").glob("*.parquet"))]
    return {path:hashlib.sha256(path.read_bytes()).hexdigest() for path in paths if path.is_file()}


def check(path, write, saved):
    doc = nbformat.read(path, as_version=4)
    nbformat.validate(doc)
    if not saved:
        NotebookClient(doc, kernel_name="python3", timeout=300, allow_errors=False,
                       record_timing=False, resources={"metadata":{"path":str(ROOT)}}).execute()
    cells = [cell for cell in doc.cells if cell.cell_type=="code"]
    assert [c.execution_count for c in cells] == list(range(1, len(cells)+1)), path.name
    for cell in cells:
        assert cell.outputs and all(o.output_type!="error" for o in cell.outputs)
        for o in cell.outputs:
            if o.output_type=="stream" and o.name=="stderr":
                raise RuntimeError(f"Unexpected kernel warning in {path.name} cell {cell.execution_count}: {o.text[:300]}")
    if "language_info" in doc.metadata:
        doc.metadata.language_info={"name":"python","version":doc.metadata.language_info.get("version","3")}
    if write:
        nbformat.write(doc, path)
    text = json.dumps(doc,ensure_ascii=False)
    for forbidden in (str(Path.home()),"/Users/","/home/","Traceback (most recent call last)"):
        if forbidden in text:
            raise ValueError(f"Unexpected private path or error in {path.name}.")
    images = sum("image/png" in output.get("data",{}) for c in cells for output in c.outputs)
    print(f"{path.name} | {len(cells)} code cells | {images} plots | all outputs present", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write",action="store_true",help="Save fresh execution outputs")
    mode.add_argument("--saved",action="store_true",help="Validate saved outputs without running")
    opts=parser.parse_args()
    paths=sorted((ROOT/"notebooks").glob("*.ipynb"))
    if len(paths)!=6:
        raise RuntimeError("The release requires six notebooks.")
    before=frozen()
    for p in paths:
        check(p, opts.write, opts.saved)
    assert before==frozen(), "A frozen research artifact changed."
