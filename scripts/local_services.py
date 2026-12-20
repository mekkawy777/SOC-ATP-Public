"""Start or stop the loopback SOC-ATP application and its training worker."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import shutil
import webbrowser
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sentinelai.file_lock import file_lock

WINDOWS = os.name == "nt"
RUNTIME = ROOT / ".runtime"
STATE = RUNTIME / "local-services.json"
WEB = ROOT / "cloud/web"
MARKER = "SOC-ATP managed local service"


@contextmanager
def lock():
    RUNTIME.mkdir(exist_ok=True)
    with file_lock(RUNTIME / "primary.lock"):
        yield


def healthy(url):
    try:
        with urlopen(url, timeout=1) as reply:
            return reply.status == 200
    except (URLError, TimeoutError):
        return False


def owned(pid, role):
    if WINDOWS:
        command = f"[Console]::OutputEncoding = [Text.UTF8Encoding]::new(); (Get-CimInstance Win32_Process -Filter 'ProcessId = {int(pid)}').CommandLine"
        result = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                capture_output=True, encoding="utf-8", errors="replace")
        value = result.stdout.strip().casefold().replace("/", "\\")
        marker = WEB / "node_modules/next/dist/bin/next" if role == "web" else Path(__file__)
        return str(marker).casefold() in value and (role == "web" or MARKER.casefold() in value and f" {role} " in value)
    result = subprocess.run(["ps", "-p", str(pid), "-o", "command="], capture_output=True, text=True)
    command = result.stdout.strip()
    if role == "web":
        if command.startswith("next-server"):
            cwd = subprocess.run(["/usr/sbin/lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"],
                                 capture_output=True, text=True).stdout
            return f"n{WEB}\n" in cwd
        return str(WEB / "node_modules/next/dist/bin/next") in command
    return str(Path(__file__)) in command and role in command


def open_browser():
    if os.getenv("SOC_ATP_NO_BROWSER") != "1":
        webbrowser.open("http://127.0.0.1:3000/")


def stop():
    active = json.loads(STATE.read_text()) if STATE.exists() else {}
    for role, pid in reversed(list(active.items())):
        if owned(pid, role):
            try:
                if WINDOWS:
                    subprocess.run(["taskkill.exe", "/PID", str(pid), "/T", "/F"],
                                   capture_output=True, check=False)
                else:
                    os.kill(pid, 15)
            except ProcessLookupError:
                pass
    deadline = monotonic() + 8
    while monotonic() < deadline and any(owned(pid, role) for role, pid in active.items()):
        sleep(.25)
    if any(owned(pid, role) for role, pid in active.items()):
        raise SystemExit("A managed service is still stopping. Retry shortly.")
    STATE.unlink(missing_ok=True)


def launch(role, args, cwd, environment):
    with (RUNTIME / f"primary-{role}.log").open("ab") as log:
        return subprocess.Popen(args, cwd=cwd, env=environment, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT, **(
                                    {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
                                    if WINDOWS else {"start_new_session": True})).pid


def start():
    if STATE.exists():
        running = json.loads(STATE.read_text())
        if all(owned(pid, role) for role, pid in running.items()) and healthy("http://127.0.0.1:3000/api/ready"):
            print("SOC-ATP is already running at http://127.0.0.1:3000")
            open_browser()
            return
        stop()
    if not (ROOT / "models/champion.joblib").is_file():
        raise SystemExit("Missing models/champion.joblib. Extract the complete SOC-ATP submission.")
    for port in (3000, 8000):
        import socket
        with socket.socket() as probe:
            if not WINDOWS:
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                raise SystemExit(f"Local port {port} is already in use.") from None
    state_dir = RUNTIME / "local-state"
    state_dir.mkdir(mode=0o700, exist_ok=True)
    for name, source in {"models": ROOT / "models", "development": ROOT / "data/processed",
                         "reviews.sqlite": ROOT / "artifacts/reviews.sqlite",
                         "development_reviews.sqlite": ROOT / "artifacts/pool_reviews.sqlite"}.items():
        destination = state_dir / name
        if not destination.is_symlink() and not destination.exists():
            if not WINDOWS:
                destination.symlink_to(source)
            elif source.is_dir():
                shutil.copytree(source, destination)
            elif source.is_file():
                shutil.copy2(source, destination)
    token_path = RUNTIME / "analyst-token.txt"
    if not token_path.exists():
        descriptor = os.open(token_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as token:
            token.write(secrets.token_urlsafe(36) + "\n")
    if WINDOWS:
        from sentinelai.feedback import history
        history(state_dir / "reviews.sqlite")
        history(state_dir / "development_reviews.sqlite")
    environment = os.environ | {"PYTHONPATH": os.pathsep.join(map(str, (ROOT / "src", ROOT))),
        "SENTINELAI_STATE_DIR": str(state_dir), "SENTINELAI_ENABLE_TRAINING": "1",
        "SENTINELAI_ADMIN_TOKEN": token_path.read_text().strip(), "NEXT_TELEMETRY_DISABLED": "1"}
    for name in ("SENTINELAI_ROOT","SENTINELAI_DATABASE_URL","SENTINELAI_READ_ONLY","SENTINELAI_CORS_ORIGINS"):
        environment.pop(name, None)
    processes = {}
    try:
        processes["api"] = launch("api", [sys.executable, str(Path(__file__)), "api", MARKER], ROOT, environment)
        processes["web"] = launch("web", ["node", str(WEB / "node_modules/next/dist/bin/next"),
                                          "start", "--hostname", "127.0.0.1", "--port", "3000"], WEB, environment)
        processes["worker"] = launch("worker", [sys.executable, str(Path(__file__)), "worker", MARKER], ROOT, environment)
        STATE.write_text(json.dumps(processes))
        deadline = monotonic() + 35
        while monotonic() < deadline:
            if healthy("http://127.0.0.1:3000/api/ready"):
                print("SOC-ATP is running at http://127.0.0.1:3000")
                open_browser()
                return
            sleep(.25)
        raise RuntimeError("Startup failed. See .runtime/primary-*.log.")
    except Exception:
        STATE.write_text(json.dumps(processes))
        stop()
        raise


def main():
    role = sys.argv[1]
    if role == "api":
        import uvicorn
        uvicorn.run("cloud.api.main:app", host="127.0.0.1", port=8000)
    elif role == "worker":
        from cloud.api.training_queue import run_one

        while True:
            run_one(Path(os.environ["SENTINELAI_STATE_DIR"]))
            sleep(2)
    elif role == "status":
        running = healthy("http://127.0.0.1:3000/api/ready")
        print("SOC-ATP is ready at http://127.0.0.1:3000/" if running else "SOC-ATP is stopped or unavailable.")
        raise SystemExit(0 if running else 1)
    elif role in {"start", "stop"}:
        with lock():
            (start if role == "start" else stop)()
    else:
        raise SystemExit("Expected start or stop.")


if __name__ == "__main__":
    main()
