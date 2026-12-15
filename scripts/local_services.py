"""Start or stop the loopback SOC-ATP application and its training worker."""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime"
STATE = RUNTIME / "local-services.json"
WEB = ROOT / "cloud/web"
MARKER = "SOC-ATP managed local service"


@contextmanager
def lock():
    RUNTIME.mkdir(exist_ok=True)
    with (RUNTIME / "primary.lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def healthy(url):
    try:
        with urlopen(url, timeout=1) as reply:
            return reply.status == 200
    except (URLError, TimeoutError):
        return False


def owned(pid, role):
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
        subprocess.run(["open", "http://127.0.0.1:3000"], check=False)


def stop():
    active = json.loads(STATE.read_text()) if STATE.exists() else {}
    for role, pid in reversed(list(active.items())):
        if owned(pid, role):
            try:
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
                                stdout=log, stderr=subprocess.STDOUT, start_new_session=True).pid


def start():
    if STATE.exists():
        running = json.loads(STATE.read_text())
        if all(owned(pid, role) for role, pid in running.items()) and healthy("http://127.0.0.1:3000/api/ready"):
            print("SOC-ATP is already running at http://127.0.0.1:3000")
            open_browser()
            return
        stop()
    for port in (3000, 8000):
        import socket
        with socket.socket() as probe:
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
            destination.symlink_to(source)
    token_path = RUNTIME / "analyst-token.txt"
    if not token_path.exists():
        descriptor = os.open(token_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as token:
            token.write(secrets.token_urlsafe(36) + "\n")
    environment = os.environ | {"PYTHONPATH": f"{ROOT / 'src'}:{ROOT}",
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
    elif role in {"start", "stop"}:
        with lock():
            (start if role == "start" else stop)()
    else:
        raise SystemExit("Expected start or stop.")


if __name__ == "__main__":
    main()
