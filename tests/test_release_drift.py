"""Release drift audit (PIPE-RELEASE-R027) with a fake HTTP layer."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import release_drift  # noqa: E402

NOW = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)


def _fake(repos: dict, index: dict):
    def get(url, token=None, raw=False):
        if url.startswith("https://pypi.org/pypi/"):
            name = url.split("/")[-2]
            return json.dumps({"releases": {v: [] for v in index[name]}}).encode() if name in index else None
        slug = url.split("/repos/Org/")[1].split("/")[0]
        r = repos.get(slug)
        if r is None:
            return None
        if "/git/matching-refs/tags/v" in url:
            target = {"type": "tag", "sha": slug}
            return json.dumps([{"ref": f"refs/tags/{t}", "object": target} for t in r.get("tags", {})]).encode()
        if "/git/tags/" in url:
            newest = max(r["tags"].values())
            return json.dumps({"tagger": {"date": newest.isoformat().replace("+00:00", "Z")}}).encode()
        if url.endswith("/contents/pyproject.toml"):
            return None if r.get("pyproject") is None else r["pyproject"].encode()
        if "/contents/.github/workflows" in url:
            flows = r.get("workflows")
            if url.endswith("/workflows"):
                return None if flows is None else json.dumps([{"name": n} for n in flows]).encode()
            return flows[url.rsplit("/", 1)[1]].encode()
        if "/commits/" in url:
            return json.dumps(
                {"commit": {"committer": {"date": r["when"].isoformat().replace("+00:00", "Z")}}}
            ).encode()
        return json.dumps({"default_branch": "main", "archived": r.get("archived", False)}).encode()

    return get


def _toml(name="Some_Pkg", version="1.2.0"):
    return f'[project]\nname = "{name}"\nversion = "{version}"\n'


def _run(repos, index):
    registry = {"owner": "Org", "repositories": [{"slug": s} for s in repos]}
    return release_drift.audit(registry, NOW, None, _fake(repos, index))


OLD = NOW - timedelta(hours=30)


def test_an_unpublished_old_version_is_reported_with_a_normalized_name() -> None:
    # spec: PIPE-RELEASE-R027
    out = _run({"a": {"pyproject": _toml(), "when": OLD}}, {"some-pkg": ["1.1.0"]})
    assert len(out) == 1 and "a: main has Some_Pkg 1.2.0 (unpublished)" in out[0]


def test_a_published_version_a_fresh_head_and_a_non_python_repo_are_clean() -> None:
    # spec: PIPE-RELEASE-R027
    repos = {
        "ok": {"pyproject": _toml(), "when": OLD},
        "fresh": {"pyproject": _toml("fresh"), "when": NOW - timedelta(hours=2)},
        "docs": {"pyproject": None, "when": OLD},
        "gone": {"pyproject": _toml("gone"), "when": OLD, "archived": True},
    }
    assert _run(repos, {"some-pkg": ["1.2.0"], "fresh": []}) == []


CALLER = "on:\n  push:\njobs:\n  pipeline:\n    uses: Org/pipelines/.github/workflows/python_pipeline.yml@main\n"
UPLOAD = "on:\n  push:\njobs:\n  up:\n    steps:\n      - uses: pypa/gh-action-pypi-publish@abc\n"
REUSABLE = "on:\n  workflow_call:\njobs:\n  up:\n    steps:\n      - run: twine upload dist/*\n"
GATES = "on:\n  pull_request:\njobs:\n  gates:\n    uses: Org/pipelines/.github/workflows/gates_pipeline.yml@main\n"


def test_a_publishing_repo_missing_from_the_index_is_reported_and_nothing_is_excluded() -> None:
    # spec: PIPE-RELEASE-R027
    repos = {
        "new": {"pyproject": _toml("new"), "when": OLD, "workflows": {"release.yml": CALLER}},
        "own": {"pyproject": _toml("own"), "when": OLD, "workflows": {"ci.yml": GATES, "pypi.yaml": UPLOAD}},
    }
    out = _run(repos, {})
    assert len(out) == 2 and all("(not on the index)" in line for line in out)
    assert not hasattr(release_drift, "EXCLUDED")


def test_a_git_only_tool_repo_is_out_of_scope_by_detection() -> None:
    # spec: PIPE-RELEASE-R027
    repos = {
        "tool": {"pyproject": _toml("tool"), "when": OLD, "workflows": {"ci.yml": GATES, "py.yml": REUSABLE}},
        "bare": {"pyproject": _toml("bare"), "when": OLD},
    }
    assert _run(repos, {}) == []


def test_the_workflow_is_scheduled_read_only_and_runs_the_script() -> None:
    # spec: PIPE-RELEASE-R027
    wf = yaml.safe_load((ROOT / ".github/workflows/release_drift.yml").read_text())
    assert wf[True]["schedule"] and wf["permissions"] == {"contents": "read"}
    assert "scripts/release_drift.py" in json.dumps(wf["jobs"]["drift"]["steps"])


def test_transient_server_errors_retry_with_bounded_backoff(monkeypatch):
    # spec: PIPE-RELEASE-R027
    import io
    import urllib.error

    sleeps, calls = [], {"n": 0}

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def flaky(req, timeout=0):
        calls["n"] += 1
        if calls["n"] < 3:
            raise urllib.error.HTTPError(req.full_url, 504, "Gateway Timeout", {}, None)
        return Resp(b"ok")

    monkeypatch.setattr(release_drift.urllib.request, "urlopen", flaky)
    monkeypatch.setattr(release_drift.time, "sleep", sleeps.append)
    assert release_drift._get("https://pypi.org/pypi/x/json") == b"ok"
    assert sleeps == [2.0, 4.0]

    def always(req, timeout=0):
        calls["n"] += 1
        raise urllib.error.HTTPError(req.full_url, 504, "Gateway Timeout", {}, None)

    calls["n"] = 0
    monkeypatch.setattr(release_drift.urllib.request, "urlopen", always)
    try:
        release_drift._get("https://pypi.org/pypi/x/json")
    except urllib.error.HTTPError as exc:
        assert exc.code == 504
    assert calls["n"] == release_drift.ATTEMPTS


def _tags(repos, index):
    registry = {"owner": "Org", "repositories": [{"slug": s} for s in repos]}
    return release_drift.unpublished_tags(registry, NOW, None, _fake(repos, index))


def test_a_newest_tag_the_index_does_not_serve_is_reported() -> None:
    # spec: PIPE-RELEASE-R018.7
    fresh = NOW - timedelta(minutes=30)
    repos = {
        # The fixed main keeps the number, so only the tag shows that 1.2.0 was never published.
        "burnt": {"pyproject": _toml("burnt"), "when": NOW, "tags": {"v1.1.0": OLD, "v1.2.0": OLD}},
        "running": {"pyproject": _toml("running"), "when": NOW, "tags": {"v1.2.0": fresh}},
        "first": {"pyproject": _toml("first"), "when": NOW, "tags": {"v0.1.0": OLD}, "workflows": {"r.yml": CALLER}},
    }
    late, pending = _tags(repos, {"burnt": ["1.1.0"], "running": ["1.1.0"]})
    assert [line.split(":")[0] for line in late] == ["burnt", "first"]
    assert "v1.2.0 was tagged" in late[0]
    assert [line.split(":")[0] for line in pending] == ["running"]


def test_a_superseded_tag_a_served_tag_and_a_tool_repository_are_clean() -> None:
    # spec: PIPE-RELEASE-R018.7
    repos = {
        "old": {"pyproject": _toml("old"), "when": OLD, "tags": {"v1.9.0": OLD, "v1.10.0": OLD, "vnext": OLD}},
        "tool": {"pyproject": _toml("tool"), "when": OLD, "tags": {"v2.0.0": OLD}},
        "gone": {"pyproject": _toml("gone"), "when": OLD, "tags": {"v1.0.0": OLD}, "archived": True},
    }
    assert _tags(repos, {"old": ["1.10.0"]}) == ([], [])


def test_a_late_tag_fails_the_nightly_and_a_pending_one_does_not(monkeypatch, capsys) -> None:
    # spec: PIPE-RELEASE-R018.7
    monkeypatch.setattr(release_drift, "audit", lambda *_args: [])
    monkeypatch.setattr(release_drift, "unpublished_tags", lambda *_args: ([], ["b: v1"]))
    assert release_drift.main([]) == 0
    assert "PENDING b: v1" in capsys.readouterr().out
    monkeypatch.setattr(release_drift, "unpublished_tags", lambda *_args: (["a: v1"], []))
    assert release_drift.main([]) == 1
    assert "UNPUBLISHED a: v1" in capsys.readouterr().out
