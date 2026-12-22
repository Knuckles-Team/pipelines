"""fast-tests: the affected tests only, under a hard wall-clock cap (pre-push).

Wraps ``pr-test-scope`` (CI-STANDARD pre-push): the base of a push is
where its own commits start: the remote head it pushes over, or the fork point
from ``origin/main`` after a rebase or a merge of main (``upstream_base``),
unless ``--base-ref`` is given. A push whose base cannot be found runs every
test; outside a push the uncommitted paths count. ``NONE`` and ``FULL`` run nothing locally -- the full suite belongs to
main CI -- and say so. A selected subset runs under the repository's declared
marker expression plus ``not browser``, under ``--timeout`` seconds (default
120); exceeding it fails the hook (exit 1) rather than hanging a push. The run
has its own process group, and the whole group ends with the hook: at the cap,
on an interruption and after a normal end.
"""

from __future__ import annotations

import argparse
import configparser
import shutil
import os
import shlex
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET  # noqa: S405 - the file is written by our own pytest run
from pathlib import Path

from pipelines_hooks.ci_replica.test_scope import FULL, NONE, _python_scope
from pipelines_hooks.clones.dupehound import changed_paths
from pipelines_hooks.core.baseref import upstream_base
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.core.settings import setting
from pipelines_hooks.validation.runner import execute

DEFAULT_TIMEOUT_SECONDS = 120


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="fast-tests", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--base-ref", default=None)
    parser.add_argument("--src-root", default="arbora")
    parser.add_argument("--tests-root", default="tests")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    return parser.parse_args(argv)


#: Browser tests drive a real headless browser and are slow by nature: a repository's own browser workflow proves them.
DESELECT_MARKER = "not browser"


def _ini_parser(path: Path) -> configparser.ConfigParser:
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.read(path, encoding="utf-8")
    return parser


def _ini_addopts(path: Path, section: str) -> str | None:
    """The raw ``addopts`` value of one INI-style pytest section; None when the file has no such section."""
    parser = _ini_parser(path)
    if not parser.has_section(section):
        return None
    return parser.get(section, "addopts", fallback="")


def _pyproject_ini_options(path: Path) -> dict[str, object] | None:
    """The ``[tool.pytest.ini_options]`` table of a ``pyproject.toml``; None when the file has no such table."""
    with path.open("rb") as handle:
        table = tomllib.load(handle)
    options = table.get("tool", {}).get("pytest", {}).get("ini_options")
    return options if isinstance(options, dict) else None


def _addopts_tokens(value: object) -> list[str]:
    """The addopts value as command tokens: a list stands, a string is shell-split."""
    if isinstance(value, list):
        return [str(item) for item in value]
    return shlex.split(str(value)) if value else []


def _marker_of(tokens: list[str]) -> str | None:
    """The ``-m`` expression among the addopts tokens; a later declaration wins, as on the command line."""
    marker: str | None = None
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.startswith("-m") and len(token) > 2:
            marker = token[2:]
        elif token == "-m":
            marker = tokens[index + 1] if index + 1 < len(tokens) else None
            index += 1
        index += 1
    return marker


def declared_marker(root: Path) -> str | None:
    """The ``-m`` expression a repository declares in its pytest addopts, or None.

    pytest reads the first configuration file that exists and carries its
    section, in this order: ``pytest.ini`` (``[pytest]``; the dedicated file
    counts even without the section), ``pyproject.toml``
    (``[tool.pytest.ini_options]``), ``tox.ini`` (``[pytest]``) and
    ``setup.cfg`` (``[tool:pytest]``). The first file that qualifies declares
    the addopts of the run; the files after it do not count, exactly as in
    pytest.
    """
    ini = root / "pytest.ini"
    if ini.is_file():
        return _marker_of(_addopts_tokens(_ini_addopts(ini, "pytest") or ""))
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        options = _pyproject_ini_options(pyproject)
        if options is not None:
            return _marker_of(_addopts_tokens(options.get("addopts", "")))
    for name, section in (("tox.ini", "pytest"), ("setup.cfg", "tool:pytest")):
        path = root / name
        if path.is_file():
            addopts = _ini_addopts(path, section)
            if addopts is not None:
                return _marker_of(_addopts_tokens(addopts))
    return None


def marker_expression(root: Path) -> str:
    """The ``-m`` expression the hook passes: the repository's declared selection plus ``not browser``.

    A command-line ``-m`` replaces the addopts ``-m`` expression, so the hook
    composes the repository's declared expression into its own instead of
    dropping it: ``(<declared>) and not browser``. With no declared expression
    it passes ``not browser`` alone.
    """
    declared = declared_marker(root)
    return f"({declared}) and {DESELECT_MARKER}" if declared else DESELECT_MARKER


WORKER_CAP = 8


def _workers() -> int:
    """Workers for this moment: the idle cores, at most a quarter of all (several pushes share one host)."""
    cores = os.cpu_count() or 1
    idle = cores - int(os.getloadavg()[0])
    return max(1, min(idle, cores // 4, WORKER_CAP))


def _parallel(root: Path) -> list[str]:
    """``-n`` for a repository whose environment carries pytest-xdist: the selection is spread over the free CPUs."""
    if not (root / "uv.lock").is_file() or "pytest-xdist" not in (root / "uv.lock").read_text(
        encoding="utf-8", errors="ignore"
    ):
        return []
    return ["-n", str(_workers())]


def _pytest_command(root: Path, tests: list[str], marker: str) -> list[str]:
    selection = ["-q", "-x", *_parallel(root), "-m", marker, *tests]
    if (root / "uv.lock").is_file() and shutil.which("uv"):
        return ["uv", "run", "--frozen", "pytest", *selection]
    return [sys.executable, "-m", "pytest", *selection]


def _suites_run(report: Path) -> int | None:
    """Tests recorded in a junit report, or None when pytest wrote no readable report."""
    try:
        root = ET.parse(report).getroot()  # noqa: S314 - written by the pytest run above
    except (OSError, ET.ParseError):
        return None
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    return sum(int(suite.get("tests", "0")) for suite in suites)


def _only_browser_tests(command: list[str], root: Path, marker: str) -> bool:
    """True when the selection holds browser tests and nothing else (the ``-m`` deselection emptied it)."""
    at = command.index(marker)  # the value of the ``-m`` option; the ``-m`` before it is the selector
    probe = [*command[: at - 1], "--collect-only", "-q", "-m", "browser", *command[at + 1 :]]
    return subprocess.run(probe, cwd=root, capture_output=True, check=False).returncode == 0


def require_suites(command: list[str], returncode: int, suites: int | None) -> int:
    """Fail a run that executed zero test suites, whatever the tool's own exit status."""
    if suites == 0 or returncode == 5:  # 5: pytest collected nothing
        print(f"fast-tests: no test suites ran: {' '.join(command)}", file=sys.stderr)
        return 1
    return returncode


def _selection(root: Path, args: argparse.Namespace) -> list[str]:
    """The affected tests of the own commits of a push; every test when the push has no base."""
    tests_root = args.tests_root.rstrip("/")
    base = args.base_ref
    if not base and (setting("PRE_COMMIT_FROM_REF") or setting("PRE_COMMIT_REMOTE_NAME")):
        base = upstream_base(root, None)
        if base is None:
            print("fast-tests: the base of the push was not found; every test runs")
            return [tests_root]
    return _python_scope(root, changed_paths(root, base or None), args.src_root.rstrip("/"), tests_root)


def main(argv: list[str]) -> int:
    args = _parse_args(argv)
    if args.timeout < 1:
        raise CannotRun("--timeout must be a positive number of seconds")
    root = repo_root(args.root)
    scope = _selection(root, args)
    if scope == [NONE]:
        print("fast-tests: no affected tests")
        return 0
    if scope == [FULL]:
        print("fast-tests: shared test infrastructure changed; the full suite runs in main CI")
        return 0
    marker = marker_expression(root)
    command = _pytest_command(root, scope, marker)
    with tempfile.TemporaryDirectory(prefix="fast-tests-") as tmp:
        report = Path(tmp) / "junit.xml"
        result = execute([*command, f"--junitxml={report}"], root, None, timeout=args.timeout)
        if result["outcome"] == "timeout":
            print(
                f"fast-tests: exceeded {args.timeout}s; the run was stopped and the push is refused; "
                "narrow the change or run the suite in CI",
                file=sys.stderr,
            )
            return 1
        code = result["exit_code"]
        if code == 5 and _only_browser_tests(command, root, marker):
            print("fast-tests: only browser tests are affected; the repository's browser workflow proves them")
            return 0
        return require_suites(command, code, _suites_run(report))
