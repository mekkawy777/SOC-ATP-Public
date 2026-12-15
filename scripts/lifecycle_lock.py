"""Serialize project-local lifecycle operations, with automatic lock release."""
import fcntl
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    action = sys.argv[1]
    if action not in {"start", "stop"}:
        raise SystemExit("Expected start or stop.")
    runtime = ROOT / ".runtime"
    runtime.mkdir(exist_ok=True)
    with (runtime / "lifecycle.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        code = subprocess.call(
            ["/bin/bash", str(ROOT / f"{action}.sh"), "--with-lifecycle-lock"],
            cwd=ROOT,
        )
    raise SystemExit(code)


if __name__ == "__main__":
    main()
