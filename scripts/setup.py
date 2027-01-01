"""Install locked dependencies without changing model caches or local data."""
import argparse
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"


def run(folder, *command):
    subprocess.run(command, cwd=folder, check=True)


def require_tools():
    if sys.version_info[:2] != (3, 12):
        sys.exit("Use Python 3.12 to run setup.")
    for name in ("uv", "node", "npm"):
        if not shutil.which(name):
            sys.exit(f"Missing {name}. See README for prerequisites.")
    node = subprocess.check_output(["node", "-p", "process.versions.node"], text=True).strip()
    if node != (ROOT / ".node-version").read_text().strip():
        sys.exit("Select the Node.js version in .node-version first.")


def init_env():
    target = ROOT / ".env"
    template = (ROOT / ".env.example").read_text(encoding="utf-8")
    try:
        with target.open("x", encoding="utf-8") as output:
            if os.name != "nt":
                target.chmod(0o600)
            output.write(template.replace("REPLACE_WITH_A_RANDOM_LOCAL_SECRET", secrets.token_urlsafe(48)))
    except FileExistsError:
        print("Existing .env preserved. Check SECRET_KEY before startup.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init-env", action="store_true", help="Create .env only if absent")
    args = parser.parse_args()
    require_tools()
    os.environ["UV_PROJECT_ENVIRONMENT"] = str(BACKEND / ".venv")
    run(BACKEND, "uv", "sync", "--locked", "--no-build", "--python", sys.executable)
    run(BACKEND, "uv", "pip", "check", "--python", ".venv")
    run(FRONTEND, shutil.which("npm"), "ci", "--no-fund", "--no-audit")
    if args.init_env:
        init_env()
