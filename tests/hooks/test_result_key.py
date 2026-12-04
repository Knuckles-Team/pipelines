"""The key of a check is the digest of its declared inputs (PIPE-GATES-R110.2)."""

from __future__ import annotations

import subprocess

import pytest

from pipelines_hooks.results.key import ToolUnavailable, TrackedSource, TreeSource, compute_key, selected_paths
from pipelines_hooks.results.model import CheckDeclaration
from pipelines_hooks.source_provider import blob_digest
from tests.hooks.conftest import Repo

DECL = CheckDeclaration(
    id="probe", files=("src/**",), config=("probe.cfg",), tools=("tool --version",), env=("PROBE_ENV",)
)


class Memory:
    """A fixed in-memory tree: the key vectors do not depend on a checkout."""

    def __init__(self, files: dict[str, bytes]) -> None:
        self._files = files

    def paths(self):
        return list(self._files)

    def digest(self, path):
        return blob_digest(self._files[path])


def _runner(output: str = "tool 1.0\n", code: int = 0):
    def run(argv, **_kwargs):
        return subprocess.CompletedProcess(argv, code, stdout=output, stderr="")

    return run


def _repo(repo: Repo) -> Repo:
    repo.commit({"src/a.txt": "a\n", "src/deep/c.txt": "c\n", "probe.cfg": "cfg\n", "other/b.txt": "b\n"}, "inputs")
    return repo


def _key(repo: Repo, decl: CheckDeclaration = DECL, argv=("probe",), params=None, run=None):
    return compute_key(decl, TrackedSource(repo.root), argv, params or {}, root=repo.root, run=run or _runner()).digest


def test_the_key_changes_with_a_file_a_tool_output_an_env_value_and_the_command_and_not_with_an_unrelated_file(
    repo: Repo, monkeypatch: pytest.MonkeyPatch
) -> None:
    # spec: PIPE-GATES-R110.2
    monkeypatch.delenv("PROBE_ENV", raising=False)
    _repo(repo)
    base = _key(repo)
    assert base == _key(repo)
    assert _key(repo, run=_runner("tool 2.0\n")) != base
    assert _key(repo, argv=("probe", "--strict")) != base
    assert _key(repo, params={"package": "x"}) != base
    monkeypatch.setenv("PROBE_ENV", "1")
    assert _key(repo) != base
    monkeypatch.delenv("PROBE_ENV")
    repo.write("other/b.txt", "changed\n")
    assert _key(repo) == base
    repo.write("src/deep/c.txt", "dirty\n")
    assert _key(repo) != base
    repo.git("checkout", "--", "src/deep/c.txt")
    assert _key(repo) == base
    repo.write("probe.cfg", "other\n")
    assert _key(repo) != base


def test_a_failing_tool_refuses_and_the_tree_mode_equals_the_checkout_mode(repo: Repo) -> None:
    # spec: PIPE-GATES-R110.2
    _repo(repo)
    with pytest.raises(ToolUnavailable, match="RESULT_TOOL_UNAVAILABLE"):
        _key(repo, run=_runner(code=1))

    def missing(argv, **_kwargs):
        raise FileNotFoundError(argv[0])

    with pytest.raises(ToolUnavailable, match="RESULT_TOOL_UNAVAILABLE"):
        _key(repo, run=missing)

    def slow(argv, **_kwargs):
        raise subprocess.TimeoutExpired(argv, 10)

    with pytest.raises(ToolUnavailable, match="RESULT_TOOL_UNAVAILABLE"):
        _key(repo, run=slow)
    on_disk = _key(repo)
    from_tree = compute_key(DECL, TreeSource(repo.root, "HEAD"), ("probe",), {}, root=repo.root, run=_runner())
    assert from_tree.digest == on_disk
    assert selected_paths(["src/a.txt", "src/deep/c.txt", "srcx", "a/src/a.txt"], ["src/**"]) == [
        "src/a.txt",
        "src/deep/c.txt",
    ]
    assert selected_paths(["a.py", "d/b.py", "d/b.pyc"], ["**/*.py"]) == ["a.py", "d/b.py"]


def test_fixed_declarations_have_fixed_keys() -> None:
    # spec: PIPE-GATES-R110.2
    decl = CheckDeclaration(id="fmt", files=("src/**",), config=("cfg.toml",))
    source = Memory({"src/a.rs": b"fn a() {}\n", "cfg.toml": b"x = 1\n", "docs/readme.md": b"hi\n"})
    key = compute_key(decl, source, ("cargo", "fmt"), {"package": "core"})
    assert key.digest == EXPECTED_VECTOR
    assert key.short == EXPECTED_VECTOR.removeprefix("sha256:")[:12]


EXPECTED_VECTOR = "sha256:815c9c2702699b6c37ce4ed2e9766543d5ae66df8474f16deb4546089d25230f"


def test_an_internal_input_is_answered_in_process_and_a_missing_package_refuses(repo: Repo) -> None:
    # spec: PIPE-GATES-R110.2
    def never(argv, **_kwargs):
        raise AssertionError("an internal input must not spawn a process")

    ok = CheckDeclaration(
        id="probe", files=("src/**",), tools=("internal:version:pytest",), commands=("internal:spec-state",)
    )
    _repo(repo)
    key = compute_key(ok, TrackedSource(repo.root), ("probe",), {}, root=repo.root, run=never)
    assert key.digest.startswith("sha256:")
    missing = CheckDeclaration(id="probe", tools=("internal:version:no-such-distribution",))
    with pytest.raises(ToolUnavailable, match="RESULT_TOOL_UNAVAILABLE"):
        compute_key(missing, TrackedSource(repo.root), ("probe",), {}, root=repo.root, run=never)
