"""Package a runnable demo without bundling raw data, history, or credentials."""
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT.parent / "outputs"


def main():
    OUTPUTS.mkdir(exist_ok=True)
    names = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT
    ).decode().strip("\x00").split("\x00")
    names += ["models/champion.joblib"] + [
        f"data/processed/{partition}.parquet"
        for partition in ("base", "pool", "gate", "calibration", "policy")
    ]
    archive = OUTPUTS / "SentinelAI_Portable_Project.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as package:
        for name in sorted(set(names)):
            source = ROOT / name
            if source.is_file():
                package.write(source, "SentinelAI/" + name)
    with ZipFile(archive) as package:
        assert package.testzip() is None
        assert "SentinelAI/models/champion.joblib" in package.namelist()
        assert all("/data/raw/" not in name and not name.endswith(".sqlite")
                   for name in package.namelist())
    academic = OUTPUTS / "SentinelAI_Academic_Submission.zip"
    submission = ROOT / "docs/submission"
    with ZipFile(academic, "w", ZIP_DEFLATED) as package:
        for path in sorted(submission.rglob("*")):
            if path.is_file() and not any(part.startswith(".") for part in path.relative_to(submission).parts):
                package.write(path, "submission/" + path.relative_to(submission).as_posix())
    print(archive)
    print(academic)


if __name__ == "__main__":
    main()
