"""Compare published archives byte-for-byte with their project sources."""
from hashlib import file_digest, sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT.parent / "outputs"
REQUIRED = {
    "SentinelAI_Portable_Project.zip": {
        "start.sh", "stop.sh", "setup.sh", "Start_SentinelAI.command",
        "models/champion.joblib", "data/processed/pool.parquet",
        "app/main.py", "artifacts/metrics.json", "artifacts/official_test.json",
        "artifacts/retraining_verification.json", "artifacts/global_shap.csv",
        "notebooks/SentinelAI.ipynb",
    },
    "SentinelAI_Academic_Submission.zip": {
        "Phase1_Proposal.pdf", "Phase1_Proposal.docx", "Phase1_Presentation.pptx",
        "Phase2_Final_Report.pdf", "Phase2_Final_Report.docx", "Phase2_Presentation.pptx",
        "MACOS_DEPLOYMENT.md", "RUBRIC_COMPLIANCE.md", "ORAL_DEFENSE.md",
        "figures/dashboard_queue.png", "figures/dashboard_investigation.png",
    },
}
LAUNCHERS = {"start.sh", "stop.sh", "setup.sh", "Start_SentinelAI.command"}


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
        prefix = "SentinelAI" if portable else "submission"
        print(f"{name}: {verify_archive(OUTPUTS / name, prefix, root, required)} matching files")
    exported = OUTPUTS / "SentinelAI_Delivery.md"
    assert exported.read_bytes() == (ROOT / "FINAL_DELIVERY.md").read_bytes()
    alias = OUTPUTS / "FINAL_DELIVERY.md"
    if alias.exists():
        assert alias.read_bytes() == exported.read_bytes()
    files = [*(OUTPUTS / name for name in REQUIRED), exported]
    if alias.exists():
        files.append(alias)
    with (OUTPUTS / "SentinelAI_SHA256SUMS.txt").open("w") as checksums:
        for path in files:
            with path.open("rb") as source:
                print(f"{file_digest(source, 'sha256').hexdigest()}  {path.name}", file=checksums)


if __name__ == "__main__":
    main()
