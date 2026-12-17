"""PIPE-GATES-R109: the organization dependency audit with a fake HTTP layer."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import dependency_audit  # noqa: E402

UV_A = '[[package]]\nname = "demo"\nversion = "1.0.0"\nsource = { editable = "." }\n\n' + "".join(
    f'[[package]]\nname = "{n}"\nversion = "{v}"\nsource = {{ registry = "https://pypi.org/simple" }}\n\n'
    for n, v in (("pydantic", "2.14.1"), ("httpx", "0.29.0"), ("My_Pkg", "1.0"))
)
UV_B = "".join(
    f'[[package]]\nname = "{n}"\nversion = "{v}"\nsource = {{ registry = "https://pypi.org/simple" }}\n\n'
    for n, v in (("pydantic", "2.14.4"), ("httpx", "0.29.0"))
)
PNPM = "lockfileVersion: '9.0'\npackages:\n  react@19.1.0:\n    resolution: {}\n  '@scope/pkg@2.0.0':\n    resolution: {}\n"
SDK = (
    '[project]\nname = "scion-sdk"\ndependencies = ["pydantic>=2", "httpx>=0.29"]\n'
    '[project.optional-dependencies]\ntesting = ["pytest>=9"]\nother = ["fastmcp>=4"]\n'
)
NEWEST = {("pypi", "pydantic"): "2.14.4", ("pypi", "httpx"): "0.29.0", ("pypi", "my-pkg"): "1.0",
          ("npm", "react"): "19.2.0", ("npm", "@scope/pkg"): "2.0.0"}  # fmt: skip


def _fake(calls: list[str]):
    def get(url: str, token, body, raw, method):  # noqa: ANN001
        calls.append(url)
        if url.endswith("/graphql"):
            query = json.loads(body)["query"]
            data = {}
            for i in range(query.count(":repository(")):
                state = {"isArchived": i == 2, "defaultBranchRef": {"name": "main"}, "uv": {"oid": "x"}, "pnpm": None}
                if i == 1:
                    state["pnpm"] = {"oid": "y"}
                data[f"r{i}"] = state
            return json.dumps({"data": data}).encode()
        if url.endswith("repos/Org/a/contents/uv.lock?ref=main"):
            return UV_A.encode()
        if url.endswith("repos/Org/b/contents/uv.lock?ref=main"):
            return UV_B.encode()
        if url.endswith("repos/Org/b/contents/pnpm-lock.yaml?ref=main"):
            return PNPM.encode()
        if url.endswith("repos/Org/scion-sdk/contents/pyproject.toml"):
            return SDK.encode()
        raise AssertionError(url)

    return get


def _locks():
    calls: list[str] = []
    client = dependency_audit.Client(None, get=_fake(calls))
    state = dependency_audit.repository_state(client, "Org", ["a", "b", "archived"])
    return client, calls, dependency_audit.read_locks(client, "Org", state)


@pytest.mark.spec("PIPE-GATES-R109.6")
def test_metadata_is_one_batched_query_and_archived_repositories_are_not_read() -> None:
    client, calls, locks = _locks()
    assert sum(url.endswith("/graphql") for url in calls) == 1
    assert sorted(locks["pypi"]) == ["a", "b"] and sorted(locks["npm"]) == ["b"]
    assert not any("archived" in url for url in calls if "contents" in url)
    assert locks["pypi"]["a"]["my-pkg"] == {"1.0"} and "demo" not in locks["pypi"]["a"]
    assert locks["npm"]["b"] == {"react": {"19.1.0"}, "@scope/pkg": {"2.0.0"}}


@pytest.mark.spec("PIPE-GATES-R109.6")
def test_a_package_at_two_versions_and_a_package_below_the_newest_are_reported() -> None:
    _, _, locks = _locks()
    rows = dependency_audit.audit(locks, lambda eco, name: NEWEST[(eco, name)])
    by = {(r[0], r[2]): r for r in rows}
    assert set(by) == {
        ("DEP_VERSION_DIVERGED", "pydantic"),
        ("DEP_NOT_NEWEST", "pydantic"),
        ("DEP_NOT_NEWEST", "react"),
    }
    assert by[("DEP_VERSION_DIVERGED", "pydantic")][4] == {"2.14.1": ["a"], "2.14.4": ["b"]}
    assert by[("DEP_NOT_NEWEST", "pydantic")][4] == {"2.14.1": ["a"]}
    assert by[("DEP_NOT_NEWEST", "react")][3] == "19.2.0"


@pytest.mark.spec("PIPE-GATES-R109.6")
def test_a_difference_between_the_gate_table_and_the_published_sdk_is_reported() -> None:
    client = dependency_audit.Client(None, get=_fake([]))
    stale = dependency_audit.stale_table(client, "Org")
    assert any("`fastmcp` is in extra `other`" in line for line in stale)
    assert not any(line.startswith("DEP_EXTRAS_STALE: `pytest`") for line in stale)
    assert any("is in the gate table, not in scion-sdk" in line for line in stale)


@pytest.mark.spec("PIPE-GATES-R109.7")
def test_the_request_budget_is_enforced_and_the_issue_is_updated_in_place() -> None:
    client = dependency_audit.Client(None, max_calls=1, get=_fake([]))
    client.github("https://api.github.com/graphql", json.dumps({"query": ""}).encode())
    with pytest.raises(dependency_audit.BudgetExceeded):
        client.github("https://api.github.com/graphql", b"{}")
    sent: list[tuple[str, str | None]] = []

    def get(url, token, body, raw, method):  # noqa: ANN001
        sent.append((url, method))
        if "labels=dependency-audit" in url:
            return json.dumps([{"number": 7, "html_url": "https://example.org/7"}]).encode()
        return b"{}"

    updating = dependency_audit.Client(None, get=get)
    assert dependency_audit.upsert_issue(updating, "Org", "pipelines", "body") == "https://example.org/7"
    assert sent[-1] == ("https://api.github.com/repos/Org/pipelines/issues/7", "PATCH")
    opening = dependency_audit.Client(None, get=lambda *a: b"[]" if "labels=" in a[0] else b'{"html_url": "n"}')
    assert dependency_audit.upsert_issue(opening, "Org", "pipelines", "body") == "n"


@pytest.mark.spec("PIPE-GATES-R109.7")
def test_the_issue_body_shrinks_to_counts_to_fit_the_limit() -> None:
    versions = {f"1.{i}": [f"repo-{i}-{j}" for j in range(40)] for i in range(30)}
    rows = [("DEP_VERSION_DIVERGED", "pypi", f"pkg-{n}", "9.9", versions) for n in range(40)]
    body = dependency_audit.render(rows, [], 90, 120)
    assert len(body) <= dependency_audit.BODY_LIMIT
    assert "DEP_VERSION_DIVERGED (40)" in body
    workflow = (ROOT / ".github" / "workflows" / "dependency_audit.yml").read_text(encoding="utf-8")
    assert "cron:" in workflow and "workflow_dispatch" in workflow and "issues: write" in workflow
    assert "scripts/dependency_audit.py --issue" in workflow


@pytest.mark.spec("PIPE-GATES-R109.7")
def test_a_rate_limited_index_reply_is_retried_after_the_wait_it_asks_for(monkeypatch: pytest.MonkeyPatch) -> None:
    import email.message
    import urllib.error

    limited = email.message.Message()
    limited["Retry-After"] = "7"
    replies: list[object] = [
        urllib.error.HTTPError("https://registry.example/x", 429, "Too Many Requests", limited, None),
        _Response(b"{}"),
    ]
    waits: list[float] = []

    def urlopen(request: object, timeout: float) -> object:
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(dependency_audit.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(dependency_audit.time, "sleep", waits.append)
    body = dependency_audit.Client._http("https://registry.example/x", None, None, False, None)
    assert body == b"{}"
    assert waits == [pytest.approx(7.0, abs=0.5)]


@pytest.mark.spec("PIPE-GATES-R109.7")
def test_a_wait_one_worker_was_asked_for_holds_every_worker_of_that_host(monkeypatch: pytest.MonkeyPatch) -> None:
    waits: list[float] = []
    monkeypatch.setattr(dependency_audit.time, "sleep", waits.append)
    pacer = dependency_audit.Pacer(interval=0.2)
    pacer.wait()
    assert waits == []
    pacer.hold(30.0)
    pacer.wait()
    assert waits == [pytest.approx(30.0, abs=0.5)]
    pacer.wait()
    assert waits[1] == pytest.approx(30.2, abs=0.5)


class _Response:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body
