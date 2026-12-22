"""The hook dispatcher consults the result store for every gate that has a declaration (PIPE-GATES-R110.5).

A repository declares a gate's inputs under the gate's hook id in ``.config/check-inputs.toml``; ``bundled``
declares the gates whose inputs are known for every repository. The key also carries the digest of the code
behind that one gate (``code_digest``), so a gate that changes behavior never reuses a result of its older
self and an unrelated gate's change leaves the result alone. A gate pointed at another repository with
``--root`` takes no declaration from it.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.results.bundled import BUNDLED
from pipelines_hooks.results.code_digest import gate_code_digest
from pipelines_hooks.results.declarations import DECLARATION_PATH
from pipelines_hooks.results.run_check import Invocation, Outcome, declaration_for, default_mode, satisfy


def gate_root(argv: Sequence[str]) -> Path:
    """The directory the gate examines: its ``--root`` argument, else the directory the hook runs in."""
    for index, argument in enumerate(argv):
        if argument == "--root" and index + 1 < len(argv):
            return Path(argv[index + 1])
        if argument.startswith("--root="):
            return Path(argument.removeprefix("--root="))
    return Path.cwd()


def _is_foreign(where: Path) -> bool:
    """Whether the gate examines another repository than the one it runs in."""
    try:
        return repo_root(where) != repo_root(Path.cwd())
    except CannotRun:
        return where.resolve() != Path.cwd().resolve()


def run_reusing(gate: str, argv: Sequence[str], invoke: Callable[[], Outcome]) -> Outcome:
    """``invoke`` unless a trusted green result of the gate's declared inputs already exists."""
    where = gate_root(argv)
    if gate not in BUNDLED and not (where / DECLARATION_PATH).is_file():
        return invoke()
    if _is_foreign(where):
        # Its declarations can name commands: the tree is read, never obeyed.
        return invoke()
    try:
        root = repo_root(where)
    except CannotRun:
        return invoke()
    inv = Invocation(
        check=gate,
        command=("pipelines-hook", gate, *argv),
        root=root,
        mode=default_mode(),
        params={"code": gate_code_digest(gate)},
    )
    decl = declaration_for(inv)
    if decl is None:
        return invoke()
    holder: list[Outcome] = []

    def run() -> Outcome:
        holder.append(invoke())
        return holder[0]

    status = satisfy(inv, decl, run)
    return (status, holder[0][1]) if holder else (status, True)
