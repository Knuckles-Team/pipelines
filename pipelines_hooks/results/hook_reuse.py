"""The hook dispatcher consults the result store for every gate that has a declaration (PIPE-GATES-R110.5).

A repository declares a gate's inputs under the gate's hook id in ``.config/check-inputs.toml``; this package
bundles the declaration of the gates whose inputs are only tracked files. The key also carries the digest of
this package's own source, so a gate that changes behavior never reuses a result of its older self.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from functools import lru_cache
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.results.declarations import DECLARATION_PATH
from pipelines_hooks.results.model import CheckDeclaration
from pipelines_hooks.results.run_check import Invocation, Outcome, declaration_for, default_mode, satisfy
from pipelines_hooks.source_provider import blob_digest

#: Gates whose verdict is a function of the tracked tree, this package and the codespell version, declared
#: for every repository: connector-standard reads only tracked files and runs codespell over them. A gate is
#: bundled only when it costs more than hashing the tree it reads.
BUNDLED: Mapping[str, CheckDeclaration] = {
    "connector-standard": CheckDeclaration(
        id="connector-standard", files=("**",), tools=("{python} -m codespell_lib --version",)
    ),
}


@lru_cache(maxsize=1)
def package_digest() -> str:
    """The digest of this package's source: the code that decides every gate's verdict."""
    base = Path(__file__).resolve().parent.parent
    listing = "".join(
        f"{path.relative_to(base).as_posix()}\0{blob_digest(path.read_bytes())}\n"
        for path in sorted(base.rglob("*"))
        if path.is_file() and path.suffix in {".py", ".toml"} and "__pycache__" not in path.parts
    )
    return blob_digest(listing.encode("utf-8"))


def run_reusing(gate: str, argv: Sequence[str], invoke: Callable[[], Outcome]) -> Outcome:
    """``invoke`` unless a trusted green result of the gate's declared inputs already exists."""
    if gate not in BUNDLED and not (Path.cwd() / DECLARATION_PATH).is_file():
        return invoke()
    try:
        root = repo_root(Path.cwd())
    except CannotRun:
        return invoke()
    inv = Invocation(
        check=gate,
        command=("pipelines-hook", gate, *argv),
        root=root,
        mode=default_mode(),
        params={"pipelines": package_digest()},
    )
    decl = declaration_for(inv, BUNDLED)
    if decl is None:
        return invoke()
    holder: list[Outcome] = []

    def run() -> Outcome:
        holder.append(invoke())
        return holder[0]

    status = satisfy(inv, decl, run)
    return (status, holder[0][1]) if holder else (status, True)
