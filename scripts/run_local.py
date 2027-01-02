#!/usr/bin/env python3
"""Run FounderOS AI on this computer with one command.

    python3 scripts/run_local.py            # set up (first run only) and start both servers
    python3 scripts/run_local.py --setup-only

What it does:
  1. Checks for Python 3.11+ and Node.js 20+.
  2. Creates .env from .env.example on first run, with a new random SECRET_KEY.
  3. Creates the backend virtual environment and installs the Python packages.
  4. Installs the frontend packages.
  5. Applies the database migrations.
  6. Starts the API on 127.0.0.1:8000 and the web app on 127.0.0.1:5173. Stop with Ctrl+C.

Only the Python standard library is used, so this works on macOS, Linux and Windows.
Nothing is sent over the network except the package installs from PyPI and npm.
"""

import argparse
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
ENV_FILE = ROOT / ".env"
ENV_EXAMPLE = ROOT / ".env.example"
PLACEHOLDER_KEY = "change-me-to-a-long-random-string"
WINDOWS = os.name == "nt"


def say(message: str) -> None:
    print(f"==> {message}", flush=True)


def fail(message: str) -> None:
    print(f"\nCould not start: {message}", file=sys.stderr)
    sys.exit(1)


def check_tools() -> None:
    if sys.version_info < (3, 11):
        fail(f"Python 3.11 or newer is needed. This is Python {sys.version.split()[0]}.")
    node = shutil.which("node")
    if not node or not shutil.which("npm"):
        fail("Node.js 20 or newer (with npm) is needed. Install it from https://nodejs.org and run this again.")
    major = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip().lstrip("v").split(".")[0]
    if not major.isdigit() or int(major) < 20:
        fail(f"Node.js 20 or newer is needed. Found {major or 'an unknown version'}.")


def read_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def ensure_env() -> dict[str, str]:
    if not ENV_FILE.exists():
        say("Creating .env from .env.example")
        text = ENV_EXAMPLE.read_text(encoding="utf-8")
        ENV_FILE.write_text(text, encoding="utf-8")
    values = read_env(ENV_FILE)
    if values.get("SECRET_KEY", PLACEHOLDER_KEY) in ("", PLACEHOLDER_KEY):
        lines = []
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.startswith("SECRET_KEY="):
                line = f"SECRET_KEY={secrets.token_urlsafe(64)}"
            lines.append(line)
        ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
        say("Generated a new SECRET_KEY in .env")
        values = read_env(ENV_FILE)
    return values


def venv_python() -> Path:
    return BACKEND / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")


def run(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
    result = subprocess.run(cmd, cwd=cwd, env=env)
    if result.returncode != 0:
        fail(f"'{' '.join(cmd)}' failed with exit code {result.returncode}. See the messages above.")


def setup_backend(env: dict[str, str]) -> None:
    py = venv_python()
    if not py.exists():
        say("Creating the backend virtual environment (first run only)")
        run([sys.executable, "-m", "venv", str(BACKEND / ".venv")], BACKEND)
    say("Installing backend packages")
    run([str(py), "-m", "pip", "install", "--quiet", "-r", "requirements.txt"], BACKEND)
    (BACKEND / "data").mkdir(exist_ok=True)
    say("Applying database migrations")
    run([str(py), "-m", "alembic", "upgrade", "head"], BACKEND, env=child_env(env))


def setup_frontend() -> None:
    if (FRONTEND / "node_modules").exists():
        return
    say("Installing frontend packages (first run only)")
    npm = "npm.cmd" if WINDOWS else "npm"
    cmd = [npm, "ci"] if (FRONTEND / "package-lock.json").exists() else [npm, "install"]
    run(cmd, FRONTEND)


def child_env(env: dict[str, str]) -> dict[str, str]:
    merged = dict(os.environ)
    merged.update(env)
    return merged


def wait_for(url: str, timeout: float = 60) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status < 500:
                    return True
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(1)
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Run FounderOS AI on this computer.")
    parser.add_argument("--api-port", type=int, default=8000)
    parser.add_argument("--web-port", type=int, default=5173)
    parser.add_argument("--setup-only", action="store_true", help="Prepare everything but do not start the servers.")
    args = parser.parse_args()

    check_tools()
    env = ensure_env()
    setup_backend(env)
    setup_frontend()
    if args.setup_only:
        say("Setup complete. Run this script again without --setup-only to start.")
        return

    api_env = child_env(env)
    api_env["VITE_API_TARGET"] = f"http://127.0.0.1:{args.api_port}"
    # The browser opens the web app on this port, so the API must expect that origin (links, origin checks).
    api_env["FRONTEND_ORIGIN"] = f"http://localhost:{args.web_port}"
    say(f"Starting the API on http://127.0.0.1:{args.api_port}")
    api = subprocess.Popen(
        [str(venv_python()), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(args.api_port), "--workers", "1"],
        cwd=BACKEND,
        env=api_env,
    )
    npm = "npm.cmd" if WINDOWS else "npm"
    say(f"Starting the web app on http://127.0.0.1:{args.web_port}")
    web = subprocess.Popen(
        [npm, "run", "dev", "--", "--host", "127.0.0.1", "--port", str(args.web_port), "--strictPort"],
        cwd=FRONTEND,
        env=api_env,
    )
    try:
        if wait_for(f"http://127.0.0.1:{args.web_port}/"):
            print(f"\nFounderOS AI is running.\n\n    Open: http://localhost:{args.web_port}\n\nCreate your account on the first screen. Press Ctrl+C here to stop.\n", flush=True)
        else:
            print("The web app did not answer yet. Check the messages above.", file=sys.stderr)
        while api.poll() is None and web.poll() is None:
            time.sleep(1)
        print("One of the servers stopped. Stopping the other.", file=sys.stderr)
    except KeyboardInterrupt:
        print("\nStopping FounderOS AI.", flush=True)
    finally:
        for proc in (web, api):
            if proc.poll() is None:
                proc.terminate()
        for proc in (web, api):
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    main()
