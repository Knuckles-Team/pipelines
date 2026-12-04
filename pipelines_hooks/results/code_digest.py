"""The digest of the code that decides one gate's verdict (PIPE-GATES-R110.2).

A gate's key carries the digest of its hook module, every module of this package that module imports
(transitively), the data files that sit beside them, and the versions of the third-party packages they
import. A change to an unrelated gate leaves the digest, and every stored result, alone.
"""

from __future__ import annotations

import ast
import importlib
import sys
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, packages_distributions, version
from pathlib import Path

from pipelines_hooks.source_provider import blob_digest

PACKAGE = "pipelines_hooks"
BASE = Path(__file__).resolve().parent.parent
#: Files beside a module that are code, not data.
CODE_SUFFIXES = {".py", ".pyc"}


def _module_file(name: str) -> Path | None:
    parts = name.split(".")[1:]
    if not parts:
        return BASE / "__init__.py" if (BASE / "__init__.py").is_file() else None
    relative = Path(*parts)
    for candidate in (BASE / relative.with_suffix(".py"), BASE / relative / "__init__.py"):
        if candidate.is_file():
            return candidate
    return None


def _imported(path: Path) -> tuple[set[str], set[str]]:
    """The package modules and the third-party top-level names one file imports, in any scope."""
    internal: set[str] = set()
    external: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names = [node.module, *(f"{node.module}.{alias.name}" for alias in node.names)]
        else:
            continue
        for name in names:
            top = name.split(".")[0]
            if top == PACKAGE:
                internal.add(name)
            elif top not in sys.stdlib_module_names and top != "__future__":
                external.add(top)
    return internal, external


def closure(module: str) -> tuple[list[Path], set[str]]:
    """The files of ``module`` and its imports within the package, and the third-party names they import."""
    files: dict[str, Path] = {}
    external: set[str] = set()
    pending = [module]
    while pending:
        name = pending.pop()
        parts = name.split(".")
        for depth in range(1, len(parts) + 1):  # a package's __init__ runs with every import under it
            prefix = ".".join(parts[:depth])
            path = _module_file(prefix)
            if path is None or prefix in files:
                continue
            files[prefix] = path
            internal, outside = _imported(path)
            pending.extend(internal)
            external |= outside
    return sorted(files.values()), external


def _data_files(paths: list[Path]) -> list[Path]:
    """Non-code files of every package directory the closure touches (the root directory is not walked)."""
    found: set[Path] = set()
    for directory in {path.parent for path in paths}:
        pool = directory.iterdir() if directory == BASE else directory.rglob("*")
        found |= {p for p in pool if p.is_file() and p.suffix not in CODE_SUFFIXES and "__pycache__" not in p.parts}
    return sorted(found)


def _versions(names: set[str]) -> list[str]:
    owners = packages_distributions()
    rows = set()
    for name in names:
        for dist in owners.get(name, [name]):
            try:
                rows.add(f"{dist}=={version(dist)}")
            except PackageNotFoundError:
                continue
    return sorted(rows)


@lru_cache(maxsize=None)
def module_digest(module: str) -> str:
    """The digest of ``module``'s closure: code, data files and third-party versions."""
    files, external = closure(module)
    rows = [f"{path.relative_to(BASE).as_posix()}\0{blob_digest(path.read_bytes())}" for path in files]
    rows += [f"{path.relative_to(BASE).as_posix()}\0{blob_digest(path.read_bytes())}" for path in _data_files(files)]
    rows += _versions(external)
    return blob_digest("\n".join(sorted(rows)).encode("utf-8"))


def gate_code_digest(gate: str) -> str:
    """The digest of the code behind one published gate id."""
    from pipelines_hooks.cli import GATES

    return module_digest(GATES[gate])


def loadable(module: str) -> bool:
    """Whether the module imports; a closure of a module that does not import is not a digest to trust."""
    try:
        importlib.import_module(module)
    except ImportError:
        return False
    return True


@lru_cache(maxsize=1)
def package_digest() -> str:
    """The digest of the whole package source, for ``pipelines-hook --version`` (a declared command's input)."""
    listing = "".join(
        f"{path.relative_to(BASE).as_posix()}\0{blob_digest(path.read_bytes())}\n"
        for path in sorted(BASE.rglob("*"))
        if path.is_file() and path.suffix in {".py", ".toml"} and "__pycache__" not in path.parts
    )
    return blob_digest(listing.encode("utf-8"))
