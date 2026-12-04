"""Check inputs declared for every repository (PIPE-GATES-R110.1, R110.5).

A repository's own ``.config/check-inputs.toml`` wins; these apply when it names none. Each entry is a check
whose verdict is a function of the tracked tree plus the inputs listed, and nothing the entry does not name:
a check that reads git history, the network or a file outside the tree is not declared here.
"""

from __future__ import annotations

from collections.abc import Mapping

from pipelines_hooks.results.model import CheckDeclaration

PY = ("**/*.py", "**/*.pyi")
#: The revision, touched paths, untracked files, ID index and readiness date the spec gates also read.
SPEC_STATE = "internal:spec-state"


def _decl(
    check: str,
    *,
    files: tuple[str, ...] = (),
    config: tuple[str, ...] = (),
    tools: tuple[str, ...] = (),
    commands: tuple[str, ...] = (),
) -> tuple[str, CheckDeclaration]:
    return check, CheckDeclaration(id=check, files=files, config=config, tools=tools, commands=commands)


BUNDLED: Mapping[str, CheckDeclaration] = dict(
    [
        _decl("connector-standard", files=("**",), tools=("internal:version:codespell",)),
        _decl("spec-standard", files=("**",), commands=(SPEC_STATE,)),
        _decl("plan-conformance", files=("**",), commands=(SPEC_STATE,)),
        _decl("contract-coverage", files=("**",), commands=(SPEC_STATE,)),
        _decl("ingest-worker-policy", files=("specs/ingest-worker/**",)),
        _decl("ruff-check", files=PY, config=("pyproject.toml", "ruff.toml", ".ruff.toml"), tools=("ruff --version",)),
        _decl("ruff-format", files=PY, config=("pyproject.toml", "ruff.toml", ".ruff.toml"), tools=("ruff --version",)),
        _decl(
            "mypy",
            files=PY,
            config=("pyproject.toml", "mypy.ini", ".mypy.ini", "setup.cfg", "uv.lock"),
            tools=("mypy --version",),
        ),
        _decl("bandit", files=PY, config=("pyproject.toml", ".bandit", "bandit.yaml"), tools=("bandit --version",)),
        _decl("vulture", files=PY, config=("pyproject.toml",), tools=("vulture --version",)),
        _decl(
            "codespell",
            files=("**",),
            config=("pyproject.toml", ".codespellrc", "setup.cfg"),
            tools=("codespell --version",),
        ),
    ]
)
