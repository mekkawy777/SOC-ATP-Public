"""Execute the notebook code locally against frozen release artifacts."""
import argparse
import json
from pathlib import Path
import os

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts/notebook_validation.json")
    args = parser.parse_args()
    os.chdir(ROOT)
    os.environ["SENTINELAI_NOTEBOOK_REUSE"] = "1"
    results = {}
    for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
        notebook = json.loads(path.read_text())
        scope = {"display": lambda value: value}
        count = 0
        for index, cell in enumerate(notebook["cells"], start=1):
            if cell["cell_type"] == "code":
                code = compile("".join(cell["source"]), f"{path.name}:cell {index}", "exec")
                exec(code, scope)
                count += 1
        results[path.name] = {"executed_code_cells": count}
    args.output.write_text(json.dumps({"runtime": "local Python 3.12", "notebooks": results}, indent=2))
    print(f"Executed {sum(item['executed_code_cells'] for item in results.values())} code cells.")


if __name__ == "__main__":
    main()
