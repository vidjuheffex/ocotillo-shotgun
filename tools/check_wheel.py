"""Run the offline suites against the built wheel outside the checkout."""

import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    """Test library discovery and examples with only the wheel's dependencies."""
    version = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]["version"]
    wheel = ROOT / "dist" / f"ocotillo_shotgun-{version}-py3-none-any.whl"
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("OCOTILLO_", "SHOTGUN_"))
           and key not in {"VIRTUAL_ENV", "PYTHONPATH"}}
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        scripts = root / ("env/Scripts" if os.name == "nt" else "env/bin")
        for name in ("tests.scm", "test_connection.py", "example.scm"):
            shutil.copyfile(ROOT / name, root / name)

        def run(*args):
            """Run a command in the isolated distribution check directory."""
            subprocess.run(args, cwd=root, env=env, check=True)

        run("uv", "venv", "--python", sys.executable, "env")
        run("uv", "pip", "install", "--python", scripts / "python", wheel)
        run(scripts / "ocotillo", "tests.scm")
        run(scripts / "python", "test_connection.py")
        run(scripts / "ocotillo", "example.scm")


if __name__ == "__main__":
    main()
