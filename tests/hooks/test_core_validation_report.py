"""The versioned validation report: pipelines_hooks/core/validation_report.py."""

from __future__ import annotations

import hashlib
import json

import pytest
from pydantic import ValidationError

from pipelines_hooks.core import validation_report as vr
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.validation_report import (
    CheckRecord,
    Counts,
    Evidence,
    HealthCategory,
    HealthSummary,
    RuleRecord,
    SkillInventory,
    SkillResult,
    ValidationReport,
)


PEM = "-----BEGIN PRIVATE KEY-----"  # sanitizer:ignore - synthetic PEM header, the redaction input under test
PEM_RSA = "-----BEGIN RSA PRIVATE KEY-----"  # sanitizer:ignore - synthetic PEM header, the redaction input under test


def _rule(name: str = "r1", outcome: str = "pass", **extra: object) -> RuleRecord:
    if outcome == "fail" and "evidence" not in extra:
        extra["evidence"] = (Evidence(path="src/a.py", line=3, detail="bad"),)
    return RuleRecord(rule=name, outcome=outcome, reason=f"{name} {outcome}", **extra)  # type: ignore[arg-type]


def _check(category: str = "lint", identity: str = "tool", *rules: RuleRecord, **extra: object) -> CheckRecord:
    return CheckRecord(category=category, identity=identity, rules=rules, **extra)  # type: ignore[arg-type]


def _build(*checks: CheckRecord, **extra: object) -> ValidationReport:
    return ValidationReport.build(repository="org/repo", snapshot="abc123", checks=list(checks), **extra)  # type: ignore[arg-type]


def _skill(path: str = "s/SKILL.md", status: str = "pass", **extra: object) -> SkillResult:
    return SkillResult(skill_path=path, snapshot="abc", skill_digest="d", policy_digest="p", status=status, **extra)  # type: ignore[arg-type]


# --- redact -----------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("token=abc123 rest", "token=[REDACTED] rest"),
        ("Password: hunter2", "Password: [REDACTED]"),
        ("api_key = k1", "api_key = [REDACTED]"),
        ("api-key:k1", "api-key:[REDACTED]"),
        ("apikey=k1", "apikey=[REDACTED]"),
        ("Authorization: Bearer", "Authorization: [REDACTED]"),
        ("secret=s passwd=p", "secret=[REDACTED] passwd=[REDACTED]"),
        ("ghp_" + "a" * 20 + " tail", "[REDACTED] tail"),
        ("use AKIA" + "A" * 16 + " now", "use [REDACTED] now"),
        (PEM_RSA + " body", "[REDACTED] body"),
        ("key: " + PEM, "key: [REDACTED]"),
        ("nothing sensitive here", "nothing sensitive here"),
        ("ghp_short", "ghp_short"),
        ("", ""),
    ],
)
def test_redact_replaces_credential_shaped_payloads(text: str, expected: str) -> None:
    assert vr.redact(text) == expected


def test_redact_bounds_a_long_diagnostic_after_redacting() -> None:
    exact = "x" * vr.MAX_DETAIL
    assert vr.redact(exact) == exact
    over = "y" * (vr.MAX_DETAIL + 1)
    assert vr.redact(over) == "y" * vr.MAX_DETAIL + "...[truncated]"
    assert vr.redact("token=" + "z" * 5000) == "token=[REDACTED]"


# --- Evidence / RuleRecord / CheckRecord ------------------------------------------------------


@pytest.mark.parametrize("path", ["/abs", "../up", "a/../b", "a\\b", "C:x", "z:/y", ""])
def test_evidence_paths_must_be_repository_relative(path: str) -> None:
    with pytest.raises(ValidationError):
        Evidence(path=path)


@pytest.mark.parametrize("path", ["a", "a/b.py", "a..b/c", "dir/..hidden", "xy:z"])
def test_evidence_accepts_relative_paths(path: str) -> None:
    assert Evidence(path=path).path == path


def test_evidence_redacts_text_fields_and_keeps_none() -> None:
    item = Evidence(path="a", observed="token=abc", expected=None, detail="secret: s")
    assert item.observed == "token=[REDACTED]"
    assert item.expected is None
    assert item.detail == "secret: [REDACTED]"
    assert Evidence(path="a").detail == ""


def test_evidence_lines_start_at_one_and_models_are_frozen_and_closed() -> None:
    assert Evidence(path="a", line=1).line == 1
    with pytest.raises(ValidationError):
        Evidence(path="a", line=0)
    with pytest.raises(ValidationError):
        Evidence(path="a", unknown=1)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        Evidence(path="a").path = "b"  # type: ignore[misc]


def test_a_failed_rule_must_carry_evidence_and_others_need_not() -> None:
    with pytest.raises(ValidationError, match="must carry located evidence"):
        RuleRecord(rule="r", outcome="fail", reason="x")
    assert RuleRecord(rule="r", outcome="pass", reason="x").evidence == ()
    assert RuleRecord(rule="r", outcome="skip", reason="x").required is True
    assert RuleRecord(rule="r", outcome="pass", reason="x").verbosity == "detail"
    with pytest.raises(ValidationError):
        RuleRecord(rule="", outcome="pass", reason="x")
    with pytest.raises(ValidationError):
        RuleRecord(rule="r", outcome="pass", reason="")


def test_a_cannot_run_check_needs_a_reason_and_rule_names_must_be_unique() -> None:
    with pytest.raises(ValidationError, match="cannot-run check 'tool' needs a reason"):
        CheckRecord(category="lint", identity="tool", status="cannot-run")
    ok = CheckRecord(category="lint", identity="tool", status="cannot-run", status_reason="no binary")
    assert ok.status_reason == "no binary"
    with pytest.raises(ValidationError, match="duplicate rule identity in lint/tool"):
        _check("lint", "tool", _rule("same"), _rule("same"))
    assert CheckRecord(category="c", identity="i").status == "complete"
    assert CheckRecord(category="c", identity="i").duration_ms == 0
    with pytest.raises(ValidationError):
        CheckRecord(category="c", identity="i", duration_ms=-1)


def test_skill_results_and_inventories_validate_their_consistency() -> None:
    with pytest.raises(ValidationError, match="skipped skill 's/SKILL.md' needs a reason"):
        _skill(status="skip")
    assert _skill(status="skip", skip_reason="n/a").skip_reason == "n/a"
    with pytest.raises(ValidationError):
        _skill(grade=101)
    with pytest.raises(ValidationError):
        _skill(grade=-1)
    assert _skill(grade=0).grade == 0 and _skill(grade=100).grade == 100
    with pytest.raises(ValidationError, match="non-applicability with a reason"):
        SkillInventory()
    with pytest.raises(ValidationError, match="non-applicability with a reason"):
        SkillInventory(applicable=False)
    assert SkillInventory(applicable=False, reason="no skills").results == ()
    with pytest.raises(ValidationError, match="an inventory with results is applicable"):
        SkillInventory(applicable=False, reason="r", results=(_skill(),))
    with pytest.raises(ValidationError, match="duplicate skill result identity"):
        SkillInventory(results=(_skill("a"), _skill("a")))
    assert len(SkillInventory(results=(_skill("a"), _skill("b"))).results) == 2


def test_health_summary_ties_the_score_to_its_availability_and_categories() -> None:
    measured = {"complexity": HealthCategory(status="measured", weight=1, score=90)}
    unchecked = {"complexity": HealthCategory(status="unchecked")}
    base = {"policy_version": 1, "weights": {}, "penalties": {}, "coverage": 1.0, "unscored": {}}
    assert HealthSummary(score=90, score_available=True, categories=measured, **base).score == 90  # type: ignore[arg-type]
    assert HealthSummary(score=None, score_available=False, categories=unchecked, **base).score is None  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="score availability is inconsistent"):
        HealthSummary(score=None, score_available=True, categories=measured, **base)  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="score availability is inconsistent"):
        HealthSummary(score=5, score_available=False, categories=measured, **base)  # type: ignore[arg-type]
    with pytest.raises(ValidationError, match="needs every scored category measured"):
        HealthSummary(score=90, score_available=True, categories=unchecked, **base)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        HealthSummary(score=101, score_available=True, categories=measured, **base)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        HealthSummary(score=1, score_available=True, categories=measured, **{**base, "coverage": 1.5})  # type: ignore[arg-type]


# --- tally / verdict / coverage ---------------------------------------------------------------


def test_counts_tally_each_category_outcome_and_cannot_run_check_as_a_skip() -> None:
    report = _build(
        _check("lint", "a", _rule("p", "pass"), _rule("f", "fail"), _rule("s", "skip", required=False)),
        _check("lint", "b", _rule("p2", "pass")),
        _check("type", "c", status="cannot-run", status_reason="no tool", required=False),
    )
    assert dict(report.counts) == {
        "lint": Counts(passed=2, failed=1, skipped=1),
        "type": Counts(passed=0, failed=0, skipped=1),
    }
    assert list(report.counts) == ["lint", "type"]


def test_skills_are_tallied_under_the_skill_category() -> None:
    report = _build(
        skills=SkillInventory(
            results=(
                _skill("a", "pass"),
                _skill("b", "fail", findings=(Evidence(path="x"),)),
                _skill("c", "skip", skip_reason="r"),
            )
        )
    )
    assert report.counts["skill"] == Counts(passed=1, failed=1, skipped=1)


def test_an_empty_report_passes_with_full_coverage() -> None:
    report = _build()
    assert (report.verdict, report.full_coverage, report.exit_code, dict(report.counts)) == ("pass", True, 0, {})


def test_verdict_precedence_cannot_run_then_fail_then_pass() -> None:
    passing = _check("a", "x", _rule("p"))
    failing = _check("b", "y", _rule("f", "fail"))
    required_skip = _check("c", "z", _rule("s", "skip"))
    optional_skip = _check("c", "z", _rule("s", "skip", required=False))
    unrunnable = _check("d", "w", status="cannot-run", status_reason="why")
    optional_unrunnable = _check("d", "w", status="cannot-run", status_reason="why", required=False)
    assert _build(passing).verdict == "pass"
    assert _build(failing).verdict == "fail"
    assert _build(failing).exit_code == 1
    assert _build(required_skip).verdict == "cannot-run"
    assert _build(optional_skip).verdict == "pass"
    assert _build(unrunnable).verdict == "cannot-run"
    assert _build(optional_unrunnable).verdict == "pass"
    assert _build(failing, unrunnable).verdict == "cannot-run"
    assert _build(failing, unrunnable).exit_code == 2
    assert _build(passing, optional_skip, optional_unrunnable).verdict == "pass"


def test_a_failed_skill_fails_the_report_and_a_skipped_one_does_not() -> None:
    failed = SkillInventory(results=(_skill("a", "fail", findings=(Evidence(path="x"),)),))
    assert _build(skills=failed).verdict == "fail"
    skipped = SkillInventory(results=(_skill("a", "skip", skip_reason="r"),))
    assert _build(skills=skipped).verdict == "pass"
    assert _build(skills=SkillInventory(results=(_skill("a"),))).verdict == "pass"


def test_full_coverage_is_lost_to_incomplete_checks_skipped_rules_and_skills() -> None:
    assert _build(_check("a", "x", _rule("p"))).full_coverage is True
    assert _build(_check("a", "x", _rule("s", "skip", required=False))).full_coverage is False
    assert _build(_check("a", "x", status="cannot-run", status_reason="r", required=False)).full_coverage is False
    assert _build(skills=SkillInventory(applicable=False, reason="none")).full_coverage is False
    assert _build(skills=SkillInventory(results=(_skill("a"),))).full_coverage is True
    assert _build(skills=SkillInventory(results=(_skill("a", "skip", skip_reason="r"),))).full_coverage is False
    assert (
        _build(skills=SkillInventory(results=(_skill("a", "fail", findings=(Evidence(path="x"),)),))).full_coverage
        is True
    )


# --- build ------------------------------------------------------------------------------------


def test_build_orders_checks_rules_and_skills_stably() -> None:
    report = _build(
        _check("type", "b", _rule("z"), _rule("a")),
        _check("lint", "b"),
        _check("lint", "a"),
        skills=SkillInventory(results=(_skill("s/b.md"), _skill("s/a.md"))),
    )
    assert [(c.category, c.identity) for c in report.checks] == [("lint", "a"), ("lint", "b"), ("type", "b")]
    assert [r.rule for r in report.checks[2].rules] == ["a", "z"]
    assert report.skills is not None
    assert [r.skill_path for r in report.skills.results] == ["s/a.md", "s/b.md"]


def test_build_refuses_a_duplicate_check_identity_as_cannot_run() -> None:
    with pytest.raises(CannotRun, match="^validation-report: invalid record: Value error, duplicate check identity$"):
        _build(_check("lint", "a"), _check("lint", "a"))
    _build(_check("lint", "a"), _check("type", "a"))


def test_build_refuses_an_empty_repository_or_snapshot() -> None:
    with pytest.raises(CannotRun, match="^validation-report: invalid record: "):
        ValidationReport.build(repository="", snapshot="s")
    with pytest.raises(CannotRun, match="^validation-report: invalid record: "):
        ValidationReport.build(repository="r", snapshot="")


def test_the_constructor_recomputes_counts_verdict_and_coverage() -> None:
    check = _check("lint", "a", _rule("f", "fail"))
    with pytest.raises(ValidationError, match="counts are inconsistent"):
        ValidationReport(repository="r", snapshot="s", checks=(check,), verdict="fail", full_coverage=True)
    counts = {"lint": Counts(failed=1)}
    with pytest.raises(ValidationError, match="verdict is inconsistent"):
        ValidationReport(repository="r", snapshot="s", checks=(check,), counts=counts, verdict="pass")
    skipped = _check("lint", "a", _rule("s", "skip", required=False))
    with pytest.raises(ValidationError, match="full_coverage is inconsistent"):
        ValidationReport(
            repository="r",
            snapshot="s",
            checks=(skipped,),
            counts={"lint": Counts(skipped=1)},
            verdict="pass",
            full_coverage=True,
        )
    with pytest.raises(ValidationError, match="duplicate check identity"):
        ValidationReport(repository="r", snapshot="s", checks=(check, check))


def test_exit_codes_follow_the_verdict() -> None:
    assert [_build().exit_code, _build(_check("a", "x", _rule("f", "fail"))).exit_code] == [0, 1]
    assert _build(_check("a", "x", status="cannot-run", status_reason="r")).exit_code == 2


# --- JSON -------------------------------------------------------------------------------------


def _rich() -> ValidationReport:
    return _build(
        _check(
            "lint",
            "ruff",
            _rule("r1", "fail"),
            _rule("r2", "pass"),
            command=("ruff", "check"),
            duration_ms=12,
            source_digest="s",
            scope=("src",),
        ),
        skills=SkillInventory(roots=("skills",), results=(_skill("s/SKILL.md", grade=80, lineage=("a",)),)),
    )


def test_json_round_trips_and_the_digest_is_the_hash_of_the_canonical_text() -> None:
    report = _rich()
    text = report.to_json()
    assert ValidationReport.from_json(text) == report
    assert report.digest == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert json.loads(text)["schema_version"] == "validation-report-v1"
    assert list(json.loads(text)) == sorted(json.loads(text))
    assert text.startswith('{\n  "checks"')
    assert _build().digest != report.digest


def test_json_keeps_non_ascii_text_unescaped() -> None:
    report = ValidationReport.build(repository="org/répo", snapshot="s")
    assert "répo" in report.to_json()
    assert ValidationReport.from_json(report.to_json()).repository == "org/répo"


def test_from_json_refuses_an_oversized_document() -> None:
    padded = " " * vr.MAX_REPORT_BYTES + _rich().to_json()
    with pytest.raises(CannotRun, match="^validation-report: document exceeds the size bound$"):
        ValidationReport.from_json(padded)
    exact_limit = _rich().to_json()
    exact = exact_limit + " " * (vr.MAX_REPORT_BYTES - len(exact_limit.encode("utf-8")))
    assert len(exact.encode("utf-8")) == vr.MAX_REPORT_BYTES
    assert ValidationReport.from_json(exact) == _rich()


def test_the_size_bound_counts_bytes_not_characters() -> None:
    wide = '{"x": "' + "é" * (vr.MAX_REPORT_BYTES // 2) + '"}'
    assert len(wide) < vr.MAX_REPORT_BYTES < len(wide.encode("utf-8"))
    with pytest.raises(CannotRun, match="exceeds the size bound"):
        ValidationReport.from_json(wide)


@pytest.mark.parametrize("text", ["", "{", "not json", '{"schema_version": "validation-report-v1"'])
def test_from_json_refuses_malformed_or_truncated_text(text: str) -> None:
    with pytest.raises(CannotRun, match="^validation-report: malformed or truncated JSON: "):
        ValidationReport.from_json(text)


@pytest.mark.parametrize("text", ["[]", "3", '"x"', "{}", '{"schema_version": "v2"}', "null"])
def test_from_json_refuses_an_unsupported_schema(text: str) -> None:
    with pytest.raises(CannotRun, match="^validation-report: unsupported schema version$"):
        ValidationReport.from_json(text)


def test_from_json_refuses_tampering_naming_the_first_problem_and_location() -> None:
    payload = json.loads(_rich().to_json())
    payload["verdict"] = "pass"
    with pytest.raises(
        CannotRun, match=r"^validation-report: refused: Value error, verdict is inconsistent with the records at $"
    ):
        ValidationReport.from_json(json.dumps(payload))
    payload = json.loads(_rich().to_json())
    payload["checks"][0]["duration_ms"] = -5
    with pytest.raises(
        CannotRun, match=r"refused: Input should be greater than or equal to 0 at checks\.0\.duration_ms$"
    ):
        ValidationReport.from_json(json.dumps(payload))
    payload = json.loads(_rich().to_json())
    payload["extra"] = 1
    with pytest.raises(CannotRun, match=r"refused: Extra inputs are not permitted at extra$"):
        ValidationReport.from_json(json.dumps(payload))


# --- Markdown ---------------------------------------------------------------------------------


def test_markdown_renders_the_report_and_never_the_raw_html() -> None:
    report = _build(
        _check(
            "lint",
            "ruff",
            _rule(
                "r1",
                "fail",
                evidence=(Evidence(path="src/a.py", line=3, detail="uses <b>bold</b>"), Evidence(path="b.py")),
            ),
            _rule("r2", "pass"),
            command=("ruff", "check", "."),
            duration_ms=12,
        ),
        _check("type", "mypy", status="cannot-run", status_reason="missing\nbinary", required=False),
        skills=SkillInventory(
            roots=("skills", "more"),
            results=(
                _skill("s/a.md", "pass", grade=80, lineage=("parent",)),
                _skill("s/b.md", "skip", skip_reason="not relevant"),
                _skill("s/c.md", "fail", findings=(Evidence(path="s/c.md", line=2, detail="weak"),)),
            ),
        ),
    )
    lines = report.to_markdown().splitlines()
    assert lines[0] == "# validation-report-v1"
    assert lines[1:5] == ["- repository: org/repo", "- snapshot: abc123", "- verdict: fail", "- full coverage: false"]
    assert "- lint: 1 pass, 1 fail, 0 skip" in lines
    assert "- type: 0 pass, 0 fail, 1 skip" in lines
    assert "- skill: 1 pass, 1 fail, 1 skip" in lines
    assert "## lint: ruff" in lines
    assert "- invocation: complete" in lines
    assert "- command: ruff check ." in lines
    assert "- duration: 12 ms" in lines
    assert "- r1: FAIL: r1 fail" in lines
    assert "  - src/a.py:3 uses \\<b\\>bold\\</b\\>" in lines
    assert "  - b.py" in lines
    assert "- r2: PASS: r2 pass" in lines
    assert "## type: mypy" in lines
    assert "- invocation: cannot-run (missing binary)" in lines
    assert "- command: none" in lines
    assert "- duration: 0 ms" in lines
    assert "## skills" in lines
    assert "- roots: skills, more" in lines
    assert "- s/a.md: PASS grade=80" in [line.replace("\\", "") for line in lines]
    assert "  - lineage parent" in lines
    assert "  - skip: not relevant" in lines
    assert "  - s/c.md:2 weak" in [line.replace("\\", "") for line in lines]
    assert report.to_markdown().endswith("\n")
    assert "<b>" not in report.to_markdown()


def test_markdown_with_no_skills_section_roots_or_applicability() -> None:
    assert "## skills" not in _build().to_markdown()
    plain = _build(skills=SkillInventory(applicable=False, reason="no skills here")).to_markdown().splitlines()
    assert "- roots: none" in plain
    assert "- not applicable: no skills here" in plain
    applicable = _build(skills=SkillInventory(results=(_skill("s/a.md"),))).to_markdown().splitlines()
    assert not [line for line in applicable if line.startswith("- not applicable")]


def test_markdown_omits_the_invocation_reason_when_there_is_none() -> None:
    assert "- invocation: complete" in _build(_check("a", "x")).to_markdown().splitlines()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("plain", "plain"),
        ("a\nb\t c", "a b c"),
        ("  padded  ", "padded"),
        ("*_`#<>[](){}+!|~\\", "\\*\\_\\`\\#\\<\\>\\[\\]\\(\\)\\{\\}\\+\\!\\|\\~\\\\"),
        ("", ""),
    ],
)
def test_md_escapes_metacharacters_and_flattens_whitespace(value: str, expected: str) -> None:
    assert vr._md(value) == expected


def test_evidence_line_shows_the_location_only_when_a_line_is_known() -> None:
    assert vr._evidence_line(Evidence(path="a/b.py", line=7, detail="why")) == "a/b.py:7 why"
    assert vr._evidence_line(Evidence(path="a/b.py", detail="why")) == "a/b.py why"
    assert vr._evidence_line(Evidence(path="a/b.py", line=7)) == "a/b.py:7"
    assert vr._evidence_line(Evidence(path="a/b.py")) == "a/b.py"


def test_the_declared_defaults_describe_an_empty_passing_report() -> None:
    report = ValidationReport(repository="r", snapshot="s")
    assert (report.verdict, report.full_coverage, dict(report.counts), report.checks) == ("pass", True, {}, ())
    assert report == ValidationReport.build(repository="r", snapshot="s")
