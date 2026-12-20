"""Install and run the local Windows application from an extracted release."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ROOT / ".venv/Scripts/python.exe"
WEB = ROOT / "cloud/web"
RUNTIME = ROOT / ".runtime"

sys.path.insert(0, str(ROOT / "src"))
from sentinelai.file_lock import file_lock


def call(args, cwd=ROOT):
    subprocess.run(args, cwd=cwd, check=True)


def setup(force=False):
    if sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
        raise SystemExit("Install 64-bit Python 3.12 and make it available through py or PATH.")
    if not (ROOT / "models/champion.joblib").is_file():
        raise SystemExit("Missing models/champion.joblib. Extract the complete SOC-ATP submission.")
    node = shutil.which("node")
    npm = shutil.which("npm.cmd")
    if not node or not npm or not subprocess.check_output([node, "--version"], text=True).startswith("v22."):
        raise SystemExit("Install Node.js 22 and reopen this launcher.")
    RUNTIME.mkdir(exist_ok=True)
    with file_lock(RUNTIME / "setup.lock"):
        manifests = [ROOT / "requirements.txt", ROOT / "cloud/api/requirements.txt",
                     WEB / "package-lock.json", WEB / "package.json"]
        from hashlib import sha256

        stamp = sha256(b"\0".join(path.read_bytes() for path in manifests)).hexdigest()
        ready = RUNTIME / "windows-setup.txt"
        if (not force and PYTHON.is_file() and (WEB / "node_modules/next").is_dir()
                and (WEB / ".next/BUILD_ID").exists() and ready.exists() and ready.read_text() == stamp):
            return
        ready.unlink(missing_ok=True)
        if not PYTHON.exists():
            call([sys.executable, "-m", "venv", str(ROOT / ".venv")])
        call([str(PYTHON), "-m", "pip", "install", "-r", "requirements.txt", "-r", "cloud/api/requirements.txt"])
        call([str(PYTHON), "-m", "pip", "check"])
        os.environ["NEXT_TELEMETRY_DISABLED"] = "1"
        call(["cmd.exe", "/d", "/c", "npm.cmd", "ci"], WEB)
        call(["cmd.exe", "/d", "/c", "npm.cmd", "run", "build"], WEB)
        ready.write_text(stamp)


def main(action):
    if action in {"setup", "start", "streamlit"}:
        setup(action == "setup" and "--force" in sys.argv)
    if action in {"start", "stop", "status"}:
        python = PYTHON if PYTHON.exists() else Path(sys.executable)
        call([str(python), str(ROOT / "scripts/local_services.py"), action])
    elif action == "streamlit":
        os.environ["PYTHONPATH"] = str(ROOT / "src")
        call([str(PYTHON), "-m", "streamlit", "run", str(ROOT / "app/main.py"),
              "--server.address", "127.0.0.1", "--server.port", "8501",
              "--browser.gatherUsageStats", "false"])
    elif action == "token":
        token = RUNTIME / "analyst-token.txt"
        if not token.is_file():
            raise SystemExit("Start SOC-ATP before copying the administrator token.")
        subprocess.run(["clip.exe"], input=token.read_bytes().strip(), check=True)
        print("Administrator token copied to the clipboard.")


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
