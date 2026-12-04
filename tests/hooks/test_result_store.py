"""Three result stores and the trust rule (PIPE-GATES-R110.3)."""

from __future__ import annotations

import json
import threading
from datetime import timedelta

import pytest

from pipelines_hooks.results.model import SCHEMA, CheckKey, CheckResult
from pipelines_hooks.results.run_check import main as run_check
from pipelines_hooks.results.store import CiStore, LocalStore, lookup, now_utc, readable_stores, stamp, writable_store
from tests.hooks.conftest import Repo
from tests.hooks.result_support import declared, runs, sentinel_command

KEY = CheckKey(check="probe", digest="sha256:" + "ab" * 32)


def _result(
    *, producer: str, age_days: float = 0.0, outcome: str = "pass", schema: int = SCHEMA, key: str = KEY.digest
):
    return CheckResult(
        check="probe",
        key=key,
        outcome=outcome,
        producer=producer,
        duration_s=3.0,
        created_at=stamp(now_utc() - timedelta(days=age_days)),
        schema=schema,
    )


def test_ci_mode_never_reads_the_local_tier_and_a_stale_or_foreign_record_is_a_miss(
    repo: Repo, capsys: pytest.CaptureFixture[str]
) -> None:
    # spec: PIPE-GATES-R110.3
    root = repo.root
    local, ci = LocalStore(root), CiStore(root)
    local.put(_result(producer="local"))
    assert [store.tier for store in readable_stores("ci", root)] == ["ci", "engine"]
    assert [store.tier for store in readable_stores("local", root)] == ["local", "ci", "engine"]
    assert lookup(readable_stores("ci", root), "ci", KEY, 14) is None
    hit = lookup(readable_stores("local", root), "local", KEY, 14)
    assert hit is not None and hit[1] == "local"
    # a developer machine's record placed in the ci directory is a foreign producer
    ci.put(_result(producer="local"))
    assert lookup(readable_stores("ci", root), "ci", KEY, 14) is None
    assert "RESULT_UNTRUSTED" in capsys.readouterr().err
    # stale, failed, old schema and wrong key records are misses
    for bad in (
        _result(producer="ci", age_days=15),
        _result(producer="ci", outcome="fail"),
        _result(producer="ci", schema=SCHEMA + 1),
        _result(producer="ci", key="sha256:" + "cd" * 32),
    ):
        ci._path("probe", KEY.hex).parent.mkdir(parents=True, exist_ok=True)
        ci._path("probe", KEY.hex).write_text(json.dumps(bad.to_json()), encoding="utf-8")
        assert lookup(readable_stores("ci", root), "ci", KEY, 14) is None
    ci.put(_result(producer="ci"))
    good = lookup(readable_stores("ci", root), "ci", KEY, 14)
    assert good is not None and good[1] == "ci"
    assert writable_store("local", root).tier == "local" and writable_store("ci", root).tier == "ci"


def test_nothing_outside_ci_writes_the_ci_tier(repo: Repo, monkeypatch: pytest.MonkeyPatch) -> None:
    # spec: PIPE-GATES-R110.3
    monkeypatch.delenv("CI")
    assert CiStore(repo.root).put(_result(producer="ci")) is False
    assert not (repo.root / ".pipelines-results" / "probe").exists()


def test_a_volatile_check_is_never_stored_and_two_writers_do_not_conflict(
    repo: Repo, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # spec: PIPE-GATES-R110.3
    monkeypatch.delenv("CI")
    declared(repo, '[checks."probe"]\nfiles = ["src/**"]\nvolatile = true\n')
    sentinel = tmp_path / "sentinel"
    for _ in range(2):
        assert run_check(["--root", str(repo.root), "probe", "--", *sentinel_command(sentinel)]) == 0
    assert runs(sentinel) == 2
    assert not list((repo.root / ".git" / "pipelines-results").glob("**/*.json"))
    store = LocalStore(repo.root)
    writers = [threading.Thread(target=store.put, args=(_result(producer="local"),)) for _ in range(8)]
    for writer in writers:
        writer.start()
    for writer in writers:
        writer.join()
    found = store.get("probe", KEY)
    assert found is not None and found.producer == "local"
    assert len(list((repo.root / ".git" / "pipelines-results").glob("probe/*.json"))) == 1
