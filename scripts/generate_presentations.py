"""Regenerate the two editable PPTX decks using the documented artifact-tool runtime."""
import os
from pathlib import Path
import subprocess
import sys
if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Pass a new output directory. Use Node with @oai/artifact-tool available.")
    root = Path(__file__).resolve().parents[1]
    subprocess.run([os.getenv("SOC_ATP_NODE","node"), str(root/"scripts/generate_presentations.mjs"), str(Path(sys.argv[1]).resolve())], cwd=root,check=True)
