"""Assemble a clean, relocatable submission without private runtime data."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import csv
import io
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = Path.home() / "Desktop"
DATA = DESKTOP / "SOC-ATP_Real_World_Testing"


def main():
    archive = Path(sys.argv[1]) if len(sys.argv) > 1 else DESKTOP / "SOC-ATP_Final_Submission.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as release:
        def add(path, target):
            release.write(path, "SOC-ATP/" + target)

        readme = (ROOT / "README.md").read_text()
        for source, target in {
            "docs/qa/release-overview.jpg": "Application/docs/qa/release-overview.jpg",
            "docs/architecture/workflows.md": "Application/docs/architecture/workflows.md",
            "docs/deployment/macOS.md": "Documentation/Installation.md",
            "docs/model/MODEL_CARD.md": "Research/Model_Card.md",
            "docs/qa/cinematic/review.md": "Documentation/Verification.md",
            "docs/submission/COLAB_RUN.md": "Research/COLAB_RUN.md",
        }.items():
            readme = readme.replace(f"({source})", f"({target})")
        readme = readme.replace("The editable materials and rubric audit are under `docs/submission/`.",
                               "The documents are in `Documentation/`, `Presentations/` and `Research/`.")
        release.writestr("SOC-ATP/README.md", readme)
        for path in sorted(ROOT.iterdir()):
            if path.suffix in {".bat", ".command", ".sh"} or path.name in {"requirements.txt", "requirements-dev.txt"}:
                add(path, "Application/" + path.name)
        for folder in ("app", "src", "cloud/api", "cloud/web", "scripts", "tests", "branding",
                       ".streamlit", ".agents", ".github/workflows", "docs/architecture"):
            for path in sorted((ROOT / folder).rglob("*")):
                relative = path.relative_to(ROOT)
                if (not path.is_file() or any(part in {"node_modules", ".next", "__pycache__", ".pytest_cache"} for part in relative.parts)
                    or path.name in {"requirements-hosted.txt", "verify_postgres.py", "migrate.py", "package_delivery.py", "package_final.py",
                                     "verify_delivery.py", "extract_brief.swift"} or "migrations" in relative.parts
                    or path.suffix not in {".py", ".js", ".mjs", ".tsx", ".ts", ".css", ".json", ".txt", ".md",
                                           ".toml", ".yml", ".svg", ".png", ".ico", ".sql"}):
                    continue
                add(path, f"Application/{relative.as_posix()}")
        for path in sorted((ROOT / "artifacts").iterdir()):
            if path.suffix in {".json", ".csv"}:
                add(path, "Application/artifacts/" + path.name)
        add(ROOT / "cloud/__init__.py", "Application/cloud/__init__.py")
        add(ROOT / "models/champion.joblib", "Application/models/champion.joblib")
        for name in ("base", "pool", "gate", "calibration", "policy"):
            add(ROOT / f"data/processed/{name}.parquet", f"Application/data/processed/{name}.parquet")
        add(ROOT / "docs/qa/release-overview.jpg", "Application/docs/qa/release-overview.jpg")
        docs = ROOT / "docs/submission"
        add(ROOT / "docs/model/MODEL_CARD.md", "Research/Model_Card.md")
        release.writestr("SOC-ATP/Documentation/Installation.md",
            "# Installation\n\nSee [README](../README.md#start-on-windows-or-macos) for the local launchers.\n")
        for source, target in {
            "Phase1_Proposal.pdf": "Documentation/Project_Proposal.pdf",
            "Phase2_Final_Report.pdf": "Documentation/Final_Technical_Report.pdf",
            "TEAM_CONTRIBUTIONS.md": "Documentation/Team_Contributions.md",
            "Phase1_Presentation.pptx": "Presentations/Phase_1.pptx",
            "Phase2_Presentation.pptx": "Presentations/Phase_2.pptx",
            "COLAB_RUN.md": "Research/COLAB_RUN.md",
            "SOC-ATP_Colab_Demo.zip": "Research/SOC-ATP_Colab_Demo.zip",
            "DATASET_RECORD.md": "Research/DATASET_RECORD.md",
        }.items():
            add(docs / source, target)

        notebook = json.loads((docs / "SOC-ATP_Colab_Executed.ipynb").read_text())
        cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
        assert [cell["execution_count"] for cell in cells] == list(range(1, 8))
        assert all(cell["outputs"] and not any(output["output_type"] == "error" for output in cell["outputs"]) for cell in cells)
        for cell in notebook["cells"]:
            if cell["cell_type"] == "markdown":
                cell["source"] = [line.replace("SentinelAI", "SOC-ATP").replace(" · CET433", "") for line in cell["source"]]
        release.writestr("SOC-ATP/Research/SOC-ATP.ipynb", json.dumps(notebook, indent=1))
        add(DATA / "LICENSE-CDLA-Permissive-2.0.txt", "Licenses/CDLA-Permissive-2.0.txt")
        font = next((ROOT / "cloud/web/node_modules/@fontsource-variable/inter").glob("LICENSE*"))
        add(font, "Licenses/Inter.txt")
        for number, size in ((1, 100), (2, 1000), (3, 5000)):
            source = next(DATA.glob(f"{number:02d}_*.csv"))
            with source.open(newline="") as stream:
                reader = csv.DictReader(stream)
                rows = list(reader)[:size]
            assert len(rows) == size and "ActualGrade" not in reader.fieldnames
            buffer = io.StringIO(newline="")
            writer = csv.DictWriter(buffer, fieldnames=reader.fieldnames)
            writer.writeheader()
            writer.writerows(rows)
            release.writestr(f"SOC-ATP/Demo_Data/GUIDE_{size}.csv", buffer.getvalue())
            keys = {(row["OrgId"], row["IncidentId"]) for row in rows}
            assert len(keys) == size
            stem = source.stem
            with (DATA / "Ground_Truth" / f"{stem}_Answer.csv").open(newline="") as stream:
                answers_reader = csv.DictReader(stream)
                answers = [row for row in answers_reader if (row["OrgId"], row["IncidentId"]) in keys]
            assert len(answers) == size
            answer_buffer = io.StringIO(newline="")
            writer = csv.DictWriter(answer_buffer, fieldnames=answers_reader.fieldnames)
            writer.writeheader()
            writer.writerows(answers)
            release.writestr(f"SOC-ATP/Demo_Data/Reference/GUIDE_{size}_Labels.csv", answer_buffer.getvalue())
        add(ROOT / "docs/qa/professional-release.md", "Documentation/Verification.md")
        release.writestr("SOC-ATP/Demo_Data/README.md",
            "# Held-out Microsoft GUIDE v2 samples\n\nUpload any CSV to Alert triage. "
            "The three workloads contain 100, 1,000 and 5,000 distinct publisher-test incidents. "
             "Use them for inference and keep them outside the development pool. "
            "The Reference directory contains separate historical labels for scoring. "
            "Dataset attribution and license are in Research and Licenses.\n")
    with ZipFile(archive) as release:
        assert release.testzip() is None
        assert not any(any(part in {".runtime", ".venv", "raw", "node_modules", ".next"}
                           for part in Path(name).parts) or name.endswith(".sqlite") for name in release.namelist())
    print(archive)


if __name__ == "__main__":
    main()
