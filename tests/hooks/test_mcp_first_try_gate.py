"""The MCP first-try release gate reads its declaration and refuses typed (PIPE-GATES-R107).

The contract ``specs/gates/contracts/mcp-first-try-report.md`` names the test vectors this
file holds: a passing report, a below-threshold report, a regressed report and a report
whose replay differs.
"""

from __future__ import annotations

import json

import pytest

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.mcp_first_try import gate
from tests.hooks.conftest import Repo

CONFIG = {"profile": "reference", "threshold": 0.9, "min_tasks": 10}
FAILURE_KEYS = (
    "wrong_op",
    "bad_params_shape",
    "missing_param",
    "skipped_preview",
    "wrong_plan_ref",
    "hallucinated_capability",
    "refusal_misread",
    "budget_exceeded",
)


def _report(profile: str = "reference", tasks: int = 12, first_try: int = 11, state: str = "scored") -> dict:
    """A report of the contract wire shape (sorted keys); the defaults pass the declared gate."""
    rate = first_try / tasks if tasks else 0.0
    return {
        "schema": 1,
        "profile": profile,
        "suite_digest": "0" * 64,
        "engine_version": "1.0.0",
        "state": state,
        "overall": {"tasks": tasks, "first_try": first_try, "rate": rate},
        "families": {"door": {"tasks": tasks, "first_try": first_try, "rate": rate}},
        "areas": {},
        "failures": {key: 0 for key in FAILURE_KEYS},
        "dedicated_tool_candidates": [],
        "regressions": [],
    }


def _config_toml(profile: str = "reference", threshold: float = 0.9, min_tasks: int = 10) -> str:
    return f'profile = "{profile}"\nthreshold = {threshold}\nmin_tasks = {min_tasks}\n'


def _codes(verdict: gate.Verdict) -> list[str]:
    return [refusal.code for refusal in verdict.refusals]


# spec: PIPE-GATES-R107
# spec: PIPE-GATES-R107.1
def test_threshold_profile_and_coverage_are_enforced(tmp_path) -> None:
    # The declared gate passes: reference profile, rate over the threshold, enough tasks.
    assert gate.verdict(_report(), CONFIG, None).passed
    # A profile that differs from the declared one is refused.
    wrong = gate.verdict(_report(profile="local"), CONFIG, None)
    assert _codes(wrong) == ["EVAL_PROFILE_MISMATCH"]
    assert "local" in wrong.refusals[0].detail and "reference" in wrong.refusals[0].detail
    # An overall rate below the threshold is refused, naming the rate and the threshold.
    low = gate.verdict(_report(first_try=8), CONFIG, None)
    assert _codes(low) == ["EVAL_BELOW_THRESHOLD"]
    assert "0.6666666666666666" in low.refusals[0].detail and "0.9" in low.refusals[0].detail
    # Fewer tasks than min_tasks, or a family with no task, is incomplete coverage.
    small = gate.verdict(_report(tasks=5, first_try=5), CONFIG, None)
    assert "EVAL_COVERAGE_INCOMPLETE" in _codes(small)
    empty_family = _report()
    empty_family["families"] = {"door": {"tasks": 0, "first_try": 0, "rate": 0.0}}
    assert "EVAL_COVERAGE_INCOMPLETE" in _codes(gate.verdict(empty_family, CONFIG, None))
    # The declaration: only the three named keys, and a threshold inside 0 to 1.
    path = tmp_path / "mcp-first-try.toml"
    path.write_text(_config_toml(), encoding="utf-8")
    assert gate.load_config(path) == CONFIG
    path.write_text(_config_toml() + "extra = 1\n", encoding="utf-8")
    with pytest.raises(CannotRun):
        gate.load_config(path)
    path.write_text(_config_toml(threshold=1.5), encoding="utf-8")
    with pytest.raises(CannotRun):
        gate.load_config(path)
    path.write_text(_config_toml(threshold=-0.1), encoding="utf-8")
    with pytest.raises(CannotRun):
        gate.load_config(path)


# spec: PIPE-GATES-R107.2
def test_a_fall_in_rate_or_a_family_regression_is_refused_and_a_first_release_passes() -> None:
    # A first release with no previous report passes and records that it had no baseline.
    first = gate.verdict(_report(), CONFIG, None)
    assert first.passed and first.baseline is None
    # An overall rate below the previous release is refused, naming both rates and both tags.
    previous = gate.PreviousRelease(tag="v1.0.0", report=_report(first_try=12))
    fell = gate.verdict(_report(first_try=11), CONFIG, previous)
    assert "EVAL_REGRESSION" in _codes(fell)
    detail = next(r.detail for r in fell.refusals if r.code == "EVAL_REGRESSION")
    assert "v1.0.0" in detail and "0.9166666666666666" in detail and "1.0" in detail
    # A family whose rate fell by more than one task is refused, naming the family.
    prev_family = _report(tasks=20, first_try=19)
    prev_family["families"] = {"door": {"tasks": 20, "first_try": 19, "rate": 19 / 20}}
    cur_family = _report(tasks=20, first_try=16)
    cur_family["families"] = {"door": {"tasks": 20, "first_try": 16, "rate": 16 / 20}}
    family_fall = gate.verdict(cur_family, CONFIG, gate.PreviousRelease(tag="v1.0.0", report=prev_family))
    family_refusals = [r for r in family_fall.refusals if r.code == "EVAL_REGRESSION" and "door" in r.detail]
    assert family_refusals and "v1.0.0" in family_refusals[0].detail
    assert "0.8" in family_refusals[0].detail and "0.95" in family_refusals[0].detail
    # A fall of exactly one task's rate is tolerated.
    prev_one = _report(tasks=10, first_try=9)
    prev_one["families"] = {"door": {"tasks": 20, "first_try": 19, "rate": 19 / 20}}
    one_task = _report(tasks=10, first_try=9)
    one_task["families"] = {"door": {"tasks": 20, "first_try": 18, "rate": 18 / 20}}
    assert gate.verdict(one_task, CONFIG, gate.PreviousRelease(tag="v1.0.0", report=prev_one)).passed


# spec: PIPE-GATES-R107.5
def test_a_tampered_report_fails_replay(tmp_path) -> None:
    transcripts = tmp_path / "transcripts"
    transcripts.mkdir()
    (transcripts / "run-1.json").write_text("{}\n", encoding="utf-8")
    honest = json.dumps(_report(), indent=1, sort_keys=True) + "\n"
    # The replay equals the report byte for byte: no difference.
    assert gate.replay_matches(honest, transcripts, run=lambda argv: (0, honest)) is None
    # A tampered rate is refused as unreproducible, naming the first differing key.
    tampered_report = _report()
    tampered_report["overall"]["rate"] = 1.0
    tampered = json.dumps(tampered_report, indent=1, sort_keys=True) + "\n"
    assert gate.replay_matches(tampered, transcripts, run=lambda argv: (0, honest)) == "overall.rate"
    # A replay that fails to run cannot verify the report at all.
    with pytest.raises(CannotRun):
        gate.replay_matches(honest, transcripts, run=lambda argv: (1, "boom"))


def test_the_hook_refuses_a_missing_report_and_a_tampered_one(repo: Repo, monkeypatch, capsys) -> None:
    monkeypatch.setattr(gate, "previous_report", lambda repo_name: None)
    # No report was produced by this commit: EVAL_REPORT_MISSING.
    repo.commit({".config/mcp-first-try.toml": _config_toml()})
    assert repo.run("mcp-first-try", "--repo", "example/fixture") == 1
    assert "EVAL_REPORT_MISSING" in capsys.readouterr().err
    # A report the transcripts do not replay to: EVAL_REPORT_UNREPRODUCIBLE.
    honest = json.dumps(_report(), indent=1, sort_keys=True) + "\n"
    tampered_report = _report()
    tampered_report["overall"]["rate"] = 1.0
    tampered = json.dumps(tampered_report, indent=1, sort_keys=True) + "\n"
    repo.commit(
        {
            "mcp-first-try-report.json": tampered,
            "mcp-first-try-transcripts/run-1.json": "{}\n",
        }
    )
    monkeypatch.setattr(gate, "_run_replay", lambda argv: (0, honest))
    assert repo.run("mcp-first-try", "--repo", "example/fixture") == 1
    err = capsys.readouterr().err
    assert "EVAL_REPORT_UNREPRODUCIBLE" in err and "overall.rate" in err
    # The honest report of the same commit passes and records the transcript digest.
    repo.commit({"mcp-first-try-report.json": honest})
    digest_out = repo.root / "digest.json"
    assert repo.run("mcp-first-try", "--repo", "example/fixture", "--digest-out", str(digest_out)) == 0
    recorded = json.loads(digest_out.read_text(encoding="utf-8"))
    assert recorded["passed"] is True and len(recorded["transcripts_digest"]) == 64


def test_the_previous_report_is_found_beyond_the_first_page_of_releases() -> None:
    report = {"overall": {"rate": 1.0}}
    pages = {
        1: [
            {"tag_name": f"v1.{n}", "created_at": f"2026-12-{n % 28 + 1:02d}", "assets": []}
            for n in range(gate.PAGE_SIZE)
        ],
        2: [{"tag_name": "v0.9", "created_at": "2026-01-01", "assets": [{"name": gate.REPORT_ASSET, "url": "asset"}]}],
        3: [],
    }

    def fetch(url: str, accept: str = "") -> bytes:
        if url == "asset":
            return json.dumps(report).encode()
        page = int(url.rsplit("page=", 1)[1])
        return json.dumps(pages[page]).encode()

    found = gate.previous_report("example/fixture", fetch=fetch)
    assert found is not None and found.tag == "v0.9" and found.report == report
