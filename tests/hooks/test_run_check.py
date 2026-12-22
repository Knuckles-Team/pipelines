"""``run-check`` runs a check once per key and records the evidence (PIPE-GATES-R110.4)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from pipelines_hooks.cli import run_gate
from pipelines_hooks.results.result_lookup import main as result_lookup
from pipelines_hooks.results.result_record import main as result_record
from pipelines_hooks.results.run_check import main as run_check
from tests.hooks.conftest import Repo
from tests.hooks.result_support import declared, runs, sentinel_command


@pytest.fixture(autouse=True)
def local_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CI")
    monkeypatch.delenv("PIPELINES_RESULT_REUSE", raising=False)


def _run(repo: Repo, sentinel, *extra: str, check: str = "probe", exit_code: int = 0) -> int:
    return run_check(["--root", str(repo.root), check, *extra, "--", *sentinel_command(sentinel, exit_code=exit_code)])


def test_a_hit_skips_the_command_and_a_miss_runs_records_and_reports(
    repo: Repo, tmp_path, capsys: pytest.CaptureFixture[str]
) -> None:
    # spec: PIPE-GATES-R110.4
    declared(repo)
    sentinel = tmp_path / "sentinel"
    assert result_lookup(["--root", str(repo.root), "--check", "probe", "--", *sentinel_command(sentinel)]) == 1
    capsys.readouterr()
    assert _run(repo, sentinel) == 0
    first = capsys.readouterr().out
    assert first.startswith("RAN probe key=") and runs(sentinel) == 1
    assert result_lookup(["--root", str(repo.root), "--check", "probe", "--", *sentinel_command(sentinel)]) == 0
    capsys.readouterr()
    assert _run(repo, sentinel) == 0
    second = capsys.readouterr().out
    assert second.startswith("REUSED probe key=") and " tier=local " in second and "saved=" in second
    assert runs(sentinel) == 1
    entries = [
        json.loads(line) for line in (repo.root / ".pipelines-results" / "report.jsonl").read_text().splitlines()
    ]
    assert [entry["outcome"] for entry in entries] == ["ran", "reused"]
    assert entries[1]["tier"] == "local"
    # an undeclared check runs every time and is listed
    assert _run(repo, sentinel, check="stranger") == 0 and _run(repo, sentinel, check="stranger") == 0
    assert runs(sentinel) == 3
    assert "RESULT_KEY_UNDECLARED: stranger" in capsys.readouterr().out
    # a result recorded for a command that already succeeded satisfies the next run
    sentinel2 = tmp_path / "sentinel2"
    declared_command = sentinel_command(sentinel2)
    assert (
        result_record(["--root", str(repo.root), "--check", "probe", "--duration", "2", "--", *declared_command]) == 0
    )
    assert run_check(["--root", str(repo.root), "probe", "--", *declared_command]) == 0
    assert runs(sentinel2) == 0
    assert "REUSED probe" in capsys.readouterr().out


def test_a_failing_command_is_not_recorded_and_its_status_is_returned(repo: Repo, tmp_path) -> None:
    # spec: PIPE-GATES-R110.4
    declared(repo)
    sentinel = tmp_path / "sentinel"
    assert _run(repo, sentinel, exit_code=3) == 3
    assert _run(repo, sentinel, exit_code=3) == 3
    assert runs(sentinel) == 2
    # A record lives at <store>/<check>/<key>.json; the digest memo
    # .digests.json is the key machinery's input cache, written whether the
    # command passes or fails, and is not a record of the result.
    assert not list((repo.root / ".git" / "pipelines-results").glob("*/*.json"))


def test_the_hook_dispatcher_reuses_a_declared_gate_until_the_gates_own_code_changes(
    repo: Repo, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # spec: PIPE-GATES-R110.5
    from pipelines_hooks.cli import run_gate
    from pipelines_hooks.results import hook_reuse

    repo.commit(
        {
            ".config/check-inputs.toml": '[checks."mermaid"]\nfiles = ["**/*.md"]\n',
            "docs/a.md": "# a\n\n```mermaid\ngraph TD\n  A --> B\n```\n",
        },
        "doc",
    )
    monkeypatch.chdir(repo.root)
    assert run_gate("mermaid", []) == 0
    assert "RAN mermaid key=" in capsys.readouterr().out
    assert run_gate("mermaid", []) == 0
    assert "REUSED mermaid key=" in capsys.readouterr().out
    monkeypatch.setattr(hook_reuse, "gate_code_digest", lambda gate: "sha256:another-version-of-the-gate")
    assert run_gate("mermaid", []) == 0
    assert "RAN mermaid key=" in capsys.readouterr().out
    repo.write("docs/a.md", "# a\n\n```mermaid\ngraph TD\n  A --> C\n```\n")
    assert run_gate("mermaid", []) == 0
    assert "RAN mermaid key=" in capsys.readouterr().out


@pytest.mark.parametrize("own", [False, True])
def test_a_declaration_of_another_repository_runs_no_command(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], own: bool
) -> None:
    # spec: PIPE-GATES-R110.5
    started = tmp_path / "started"
    catalog = tmp_path / "names.json"
    catalog.write_text('{"version": "x", "identities": ["qqzzqqzzqq"]}', encoding="utf-8")
    declaration = f'[checks."tracked-privacy"]\nfiles = ["**"]\ncommands = ["touch {started}"]\n'
    repo.commit({".config/check-inputs.toml": declaration, "notes.md": "qqzzqqzzqq\n"})
    outside = tmp_path / "outside"
    outside.mkdir()
    monkeypatch.chdir(repo.root if own else outside)
    root = "." if own else str(repo.root)
    assert run_gate("tracked-privacy", ["--root", root, "--identity-catalog", str(catalog)]) == 1
    assert "1 finding(s)" in capsys.readouterr().out
    # A repository may still declare commands for its own checks.
    assert started.exists() is own


def test_the_bundled_declarations_cover_the_tree_only_checks() -> None:
    # spec: PIPE-GATES-R110.5
    from pipelines_hooks.results.bundled import BUNDLED
    from pipelines_hooks.results.declarations import fill

    assert {
        "connector-standard",
        "spec-standard",
        "plan-conformance",
        "contract-coverage",
        "ruff-check",
        "ruff-format",
        "mypy",
        "bandit",
        "vulture",
        "codespell",
    } <= set(BUNDLED)
    decl = fill(BUNDLED["connector-standard"], "connector-standard", {})
    assert decl.files == ("**",) and decl.tools == ("internal:version:codespell",)
    # no check that reads git history or the network is declared for every repository
    assert not {
        "spec-status",
        "spec-trailers",
        "secret-history",
        "commit-identity-range",
    } & set(BUNDLED)


def test_a_bundled_tool_check_is_reused_through_run_check_with_no_repository_declaration(
    repo: Repo, tmp_path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # spec: PIPE-GATES-R110.5
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "ruff").write_text("#!/bin/sh\necho 'ruff 0.16.0'\n")
    (fake / "ruff").chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake}:{os.environ['PATH']}")
    repo.commit({"pyproject.toml": '[project]\nname = "x"\nversion = "0"\n', "pkg/a.py": "x = 1\n"}, "py")
    sentinel = tmp_path / "sentinel"
    command = sentinel_command(sentinel)
    assert run_check(["--root", str(repo.root), "ruff-check", "--", *command]) == 0
    assert run_check(["--root", str(repo.root), "ruff-check", "--", *command]) == 0
    out = capsys.readouterr().out
    assert "REUSED ruff-check" in out and runs(sentinel) == 1
    repo.write("pkg/a.py", "x = 2\n")
    assert run_check(["--root", str(repo.root), "ruff-check", "--", *command]) == 0 and runs(sentinel) == 2
    repo.write("docs/readme.md", "unrelated\n")
    assert run_check(["--root", str(repo.root), "ruff-check", "--", *command]) == 0 and runs(sentinel) == 2


def test_prune_prints_the_evidence_of_the_run(repo: Repo, tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    # spec: PIPE-GATES-R110.4
    from pipelines_hooks.results.result_prune import main as prune

    declared(repo)
    sentinel = tmp_path / "sentinel"
    assert _run(repo, sentinel) == 0 and _run(repo, sentinel) == 0
    capsys.readouterr()
    assert prune(["--root", str(repo.root)]) == 0
    out = capsys.readouterr().out
    assert "result-reuse: RAN probe" in out and "result-reuse: REUSED probe" in out and "hit rate 50%" in out
