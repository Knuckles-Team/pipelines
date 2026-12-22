"""Install one built wheel into an empty environment and import each package it ships (PIPE-RELEASE-R018.6).

Usage: import_wheel.py <wheel>

The wheel is installed without extras, its dependencies come from the public index, and the import runs with a
clean environment outside the source tree, so it proves the file and not the checkout. Exit 1 names the package.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

INDEX = "https://pypi.org/simple"
TIMEOUT = 900
KEPT = ("PATH", "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR", "SYSTEMROOT")


def import_names(wheel: Path) -> list[str]:
    """The top-level packages and modules a wheel installs."""
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
    packages = {name.split("/", 1)[0] for name in names if name.count("/") == 1 and name.endswith("/__init__.py")}
    modules = {name.removesuffix(".py") for name in names if "/" not in name and name.endswith(".py")}
    return sorted(name for name in packages | modules if name.isidentifier())


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: import_wheel.py <wheel>", file=sys.stderr)
        return 2
    wheel = Path(argv[0]).resolve()
    names = import_names(wheel)
    if not names:
        print(f"{wheel.name} ships no importable package; nothing to import")
        return 0
    with tempfile.TemporaryDirectory(prefix="import-wheel-") as scratch:
        environment = {key: os.environ[key] for key in KEPT if key in os.environ} | {"HOME": scratch}
        python = str(Path(scratch) / "venv" / "bin" / "python")

        def run(*command: str) -> int:
            return subprocess.run(command, cwd=scratch, env=environment, check=False, timeout=TIMEOUT).returncode

        if run("uv", "--no-config", "venv", "--quiet", "--python", "3.14", "venv"):
            print("::error::cannot create the environment for the import", file=sys.stderr)
            return 1
        if run("uv", "--no-config", "pip", "install", "--quiet", "--python", python, "--index-url", INDEX, str(wheel)):
            print(f"::error::{wheel.name} does not install from the public index", file=sys.stderr)
            return 1
        for name in names:
            if run(python, "-I", "-c", "import importlib, sys; importlib.import_module(sys.argv[1])", name):
                print(f"::error::{wheel.name} is installed, but `import {name}` fails", file=sys.stderr)
                return 1
    print(f"{wheel.name} installs and imports: {', '.join(names)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
