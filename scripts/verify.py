"""Run the local checks used by CI after setup."""
import argparse
import os
import shutil

from setup import BACKEND, FRONTEND, require_tools, run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", action="store_true", help="Also query public advisory services")
    args = parser.parse_args()
    require_tools()
    os.environ.update(HF_HUB_OFFLINE="1", PYTHON_DOTENV_DISABLED="1")
    python = BACKEND / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        parser.error("Run scripts/setup.py first")
    npm = shutil.which("npm")
    run(BACKEND, python, "-m", "pytest", "-q")
    run(FRONTEND, npm, "run", "lint")
    run(FRONTEND, npm, "run", "build")
    if args.audit:
        run(FRONTEND, npm, "audit")
        for platform in ("windows", "linux"):
            run(BACKEND, "uv", "audit", "--locked", "--python-platform", platform)
