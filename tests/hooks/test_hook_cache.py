"""PIPE-GATES-R122: a stale pre-commit cache entry of the hooks is dropped, and only that entry."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from pipelines_hooks.hook_cache import Installed, drop_entries, main_head, refresh_if_stale

pytestmark = pytest.mark.spec("PIPE-GATES-R122")  # binds the stale hook cache refresh

URL = "https://example.invalid/org/pipelines"
OLD, NEW = "a" * 40, "b" * 40


def _cache(home: Path) -> Path:
    home.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(home / "db.db") as connection:
        connection.execute("CREATE TABLE repos (repo TEXT, ref TEXT, path TEXT)")
        rows = [
            (URL, "main", str(home / "hooks")),
            (f"{URL}:codespell==2.4.2", "main", str(home / "deps")),
            (f"local:pipelines-hooks @ git+{URL}@main", "1", str(home / "env")),
            ("https://example.invalid/other/tool", "main", str(home / "other")),
            (URL, "v1.0", str(home / "pinned")),
        ]
        connection.executemany("INSERT INTO repos VALUES (?, ?, ?)", rows)
    return home


def _paths(home: Path) -> set[str]:
    with sqlite3.connect(home / "db.db") as connection:
        return {Path(row[0]).name for row in connection.execute("SELECT path FROM repos")}


def _ls_remote(sha: str, calls: list[list[str]]):
    def run(command: list[str]) -> str:
        calls.append(command)
        return f"{sha}\trefs/heads/main\n"

    return run


def test_a_behind_install_drops_the_hook_repo_and_the_running_env_only(tmp_path: Path) -> None:
    home = _cache(tmp_path / "cache")
    calls: list[list[str]] = []
    env = str(home / "env" / "py_env-python3")
    dropped = refresh_if_stale(
        source=Installed(URL, OLD), home=home, now=1000.0, run=_ls_remote(NEW, calls), prefix=env
    )
    assert dropped
    assert _paths(home) == {"other", "pinned"}


def test_a_current_install_changes_nothing(tmp_path: Path) -> None:
    home = _cache(tmp_path / "cache")
    assert not refresh_if_stale(source=Installed(URL, NEW), home=home, now=1000.0, run=_ls_remote(NEW, []))
    assert len(_paths(home)) == 5


def test_the_remote_is_asked_once_per_freshness_window(tmp_path: Path) -> None:
    home = _cache(tmp_path / "cache")
    calls: list[list[str]] = []
    run = _ls_remote(NEW, calls)
    assert main_head(URL, home, now=1000.0, run=run) == NEW
    assert main_head(URL, home, now=1100.0, run=run) == NEW
    assert len(calls) == 1
    assert main_head(URL, home, now=1000.0 + 601, run=run) == NEW
    assert len(calls) == 2


def test_an_unreachable_remote_leaves_the_cache_alone(tmp_path: Path) -> None:
    home = _cache(tmp_path / "cache")

    def offline(command: list[str]) -> str:
        raise OSError("no network")

    assert not refresh_if_stale(source=Installed(URL, OLD), home=home, now=1000.0, run=offline)
    assert len(_paths(home)) == 5


def test_a_locked_cache_database_is_reported_and_not_raised(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    home = tmp_path / "cache"
    home.mkdir()
    (home / "db.db").write_text("not a database")
    assert not refresh_if_stale(source=Installed(URL, OLD), home=home, now=1000.0, run=_ls_remote(NEW, []))
    assert "could not be refreshed" in capsys.readouterr().err


def test_a_missing_database_drops_nothing(tmp_path: Path) -> None:
    assert drop_entries(tmp_path, URL, str(tmp_path / "env" / "py_env")) == 0


def test_the_installed_command_refreshes_before_the_gate_and_ci_does_not(monkeypatch: pytest.MonkeyPatch) -> None:
    from pipelines_hooks import cli, hook_cache

    seen: list[str] = []
    monkeypatch.setattr(hook_cache, "refresh_if_stale", lambda: seen.append("refresh") or False)
    monkeypatch.setattr(cli, "main", lambda: seen.append("gate") or 0)
    monkeypatch.setenv("CI", "")
    assert cli.console_main() == 0
    assert seen == ["refresh", "gate"]
    seen.clear()
    monkeypatch.setenv("CI", "true")
    assert cli.console_main() == 0
    assert seen == ["gate"]
