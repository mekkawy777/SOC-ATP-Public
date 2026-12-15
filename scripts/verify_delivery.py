"""Compare published archives byte-for-byte with their project sources."""
from hashlib import file_digest, sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT.parent / "outputs"
REQUIRED = {
    "SOC-ATP_Portable_Project.zip": {
        "start.sh", "stop.sh", "setup.sh", "Start_SOC-ATP.command",
        "Stop_SOC-ATP.command", "Start_SOC-ATP_Streamlit.command",
        "models/champion.joblib", "data/processed/pool.parquet",
        "app/main.py", "artifacts/metrics.json", "artifacts/official_test.json",
        "artifacts/retraining_verification.json", "artifacts/global_shap.csv",
        "notebooks/SOC-ATP.ipynb",
    },
    "SOC-ATP_Academic_Submission.zip": {
        "Phase1_Proposal.pdf", "Phase1_Proposal.docx", "Phase1_Presentation.pptx",
        "Phase2_Final_Report.pdf", "Phase2_Final_Report.docx", "Phase2_Presentation.pptx",
        "MACOS_DEPLOYMENT.md", "RUBRIC_COMPLIANCE.md", "ORAL_DEFENSE.md",
        "figures/dashboard_queue.png", "figures/dashboard_investigation.png",
        "COLAB_RUN.md", "SOC-ATP_Colab_Executed.ipynb", "SOC-ATP_Colab_Demo.zip",
    },
}
LAUNCHERS = {"start.sh", "stop.sh", "setup.sh", "Start_SOC-ATP.command",
             "Stop_SOC-ATP.command", "Start_SOC-ATP_Streamlit.command"}


def verify_archive(path, prefix, source, required):
    seen = set()
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        for info in archive.infolist():
            if info.is_dir() or info.filename.startswith("__MACOSX/"):
                continue
            member = PurePosixPath(info.filename)
            assert member.parts[0] == prefix and ".." not in member.parts
            relative = PurePosixPath(*member.parts[1:]).as_posix()
            assert relative not in seen
            assert not relative.startswith(("data/raw/", ".runtime/", ".venv/"))
            assert not relative.endswith((".sqlite", ".sqlite-wal", ".sqlite-shm"))
            seen.add(relative)
            with (source / relative).open("rb") as local:
                assert sha256(archive.read(info)).hexdigest() == file_digest(local, "sha256").hexdigest(), relative
            if relative in LAUNCHERS:
                assert (info.external_attr >> 16) & 0o111, relative
    assert required <= seen, required - seen
    return len(seen)


def main():
    for name, required in REQUIRED.items():
        portable = "Portable" in name
        root = ROOT if portable else ROOT / "docs/submission"
        prefix = "SOC-ATP" if portable else "submission"
        print(f"{name}: {verify_archive(OUTPUTS / name, prefix, root, required)} matching files")
    exported = OUTPUTS / "SOC-ATP_Delivery.md"
    assert exported.read_bytes() == (ROOT / "FINAL_DELIVERY.md").read_bytes()
    alias = OUTPUTS / "FINAL_DELIVERY.md"
    if alias.exists():
        assert alias.read_bytes() == exported.read_bytes()
    files = [*(OUTPUTS / name for name in REQUIRED), exported]
    if alias.exists():
        files.append(alias)
    backend = OUTPUTS / "SOC-ATP_Cloud_Backend.zip"
    if backend.exists():
        with ZipFile(backend) as package:
            assert package.testzip() is None
            names = package.namelist()
            assert "app.py" in names and "models/champion.joblib" in names
            assert all(not name.startswith("data/") and not name.endswith(".sqlite") for name in names)
            model = package.read("models/champion.joblib")
            assert sha256(model).hexdigest() in package.read("app.py").decode()
            assert model == (ROOT / "models/champion.joblib").read_bytes()
        files.append(backend)
    with (OUTPUTS / "SOC-ATP_SHA256SUMS.txt").open("w") as checksums:
        for path in files:
            with path.open("rb") as source:
                print(f"{file_digest(source, 'sha256').hexdigest()}  {path.name}", file=checksums)


if __name__ == "__main__":
    main()
