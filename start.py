"""Local launcher. Reuses an installed Python stack or creates a project virtualenv."""

import argparse
from importlib.metadata import PackageNotFoundError, version
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
import webbrowser

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
ENV = ROOT / ".venv"


def installed():
    try:
        for requirement in (BACKEND / "requirements.txt").read_text().splitlines():
            name, expected = requirement.split("==")
            if version(name) != expected:
                return False
    except PackageNotFoundError:
        return False
    return True


def interpreter():
    candidate = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if candidate.exists():
        check = subprocess.run([str(candidate), str(ROOT / "start.py"), "--check"])
        if check.returncode == 0:
            return candidate
    elif installed():
        return Path(sys.executable)
    else:
        print("Creating a local virtual environment...", flush=True)
        subprocess.run([sys.executable, "-m", "venv", str(ENV)], check=True)
    subprocess.run(
        [str(candidate), "-m", "pip", "install", "-r", str(BACKEND / "requirements.txt")],
        check=True,
    )
    return candidate


def open_when_ready(port):
    for _ in range(80):
        try:
            with socket.create_connection(("127.0.0.1", port), 0.2):
                webbrowser.open(f"http://127.0.0.1:{port}")
                return
        except OSError:
            time.sleep(0.25)


def main():
    parser = argparse.ArgumentParser(description="Adople AI Campaign Studio")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--check", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.check:
        return 0 if installed() else 1
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535.")
    if sys.version_info < (3, 11):
        parser.error("Use Python 3.11 or later.")
    if not (BACKEND / "static" / "index.html").is_file():
        parser.error("Missing web build. Run npm ci and npm run build in frontend.")
    with socket.socket() as sock:
        try:
            sock.bind(("127.0.0.1", args.port))
        except OSError:
            parser.error("Port unavailable. Try python start.py --port 8080")
    python = interpreter()
    if not args.no_browser:
        threading.Thread(target=open_when_ready, args=(args.port,), daemon=True).start()
    print(f"Opening http://127.0.0.1:{args.port}  |  Ctrl+C stops the server.", flush=True)
    try:
        return subprocess.call(
            [
                str(python),
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(args.port),
            ],
            cwd=BACKEND,
        )
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
