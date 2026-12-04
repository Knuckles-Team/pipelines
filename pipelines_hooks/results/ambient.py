"""``internal:spec-state`` (also ``python -m pipelines_hooks.results.ambient spec-state``): the non-tree inputs of the spec gates (PIPE-GATES-R110.2).

A spec gate's verdict also depends on the revision the change is measured from, the paths the change touches,
the untracked files it reads, the cross-repo ID index and the staged readiness date. The command prints one
digest of them so a declaration can name it as a ``commands`` input.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from pipelines_hooks.core.baseref import upstream_base
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import git_text, nul_split, repo_root
from pipelines_hooks.core.settings import declared_environment, setting
from pipelines_hooks.source_provider import blob_digest
from pipelines_hooks.specs import narrative, standard


def untracked_digest(root: Path) -> str:
    names = nul_split(git_text(root, ("ls-files", "-z", "--others", "--exclude-standard")))
    rows = [
        [name, blob_digest((root / name).read_bytes()) if (root / name).is_file() else "absent"]
        for name in sorted(names)
    ]
    return blob_digest(json.dumps(rows).encode("utf-8"))


def index_digest() -> str:
    path = setting("PIPELINES_SPEC_ID_INDEX")
    if not path:
        return "none"
    target = Path(path)
    return blob_digest(target.read_bytes()) if target.is_file() else "missing"


def spec_state(root: Path) -> dict[str, object]:
    try:
        base = upstream_base(root, None)
    except CannotRun:
        base = None
    return {
        "base": base or "all-history",
        "touched": sorted(narrative.touched_paths(root, None)),
        "untracked": untracked_digest(root),
        "index": index_digest(),
        "readiness_blocking": standard.readiness_blocking(),
        "readiness_env": declared_environment(standard.READINESS_ENV),
    }


def state_digest(root: Path) -> str:
    return blob_digest(json.dumps(spec_state(repo_root(root)), sort_keys=True).encode("utf-8"))


def main(argv: list[str]) -> int:
    if argv != ["spec-state"]:
        print("usage: python -m pipelines_hooks.results.ambient spec-state", file=sys.stderr)
        return 2
    print(state_digest(Path.cwd()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
