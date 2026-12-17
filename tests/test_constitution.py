"""The organization constitution: traced articles, generated sections and repository inheritance."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from scripts import check_public_specs, constitution

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / ".specify" / "memory" / "constitution.md"
TEMPLATE = ROOT / ".specify" / "templates" / "constitution-template.md"
VERSION = re.compile(
    r"\*\*Version\*\*: (\d+\.\d+\.\d+) \| \*\*Ratified\*\*: (\d{4}-\d{2}-\d{2}) \| \*\*Last amended\*\*: (\d{4}-\d{2}-\d{2})"
)
PRIVATE = re.compile(rf"{check_public_specs.PRIVATE.pattern}|\b[A-Z]{{1,2}}\d{{3,4}}\b|/srv/|/mnt/", re.IGNORECASE)
CITED = re.compile(
    r"`((?:tests|reference|scripts|pipelines_hooks|templates|specs|\.config|\.github)/[^`\s]+?)(?:::[^`]*)?`"
)


def _bodies() -> list[tuple[str, str]]:
    text = FILE.read_text(encoding="utf-8").split("## Core Principles", 1)[1].split("## Additional Constraints", 1)[0]
    chunks = re.split(r"^### ", text, flags=re.MULTILINE)[1:]
    return [(chunk.split("\n", 1)[0], chunk) for chunk in chunks]


def test_every_article_is_traced_and_has_a_plan_check() -> None:
    # spec: PIPE-GATES-R031
    bodies = _bodies()
    assert len(bodies) >= 20
    for title, body in bodies:
        assert "*Rationale*:" in body, title
        assert "**Enforced by:**" in body, title
        assert re.search(r"<!-- generated:begin constitution hooks: [\w, -]+ -->", body), title
        assert re.search(r"Standards and tests:\n\n- ", body), title
        checks = re.findall(r"^\*\*Plan check:\*\* (.+\?)$", body, flags=re.MULTILINE)
        assert len(checks) == 1, title
    text = FILE.read_text(encoding="utf-8")
    for heading in ("## Additional Constraints", "## Development Workflow", "## Governance"):
        assert heading in text
    assert VERSION.search(text)


def test_every_cited_path_exists() -> None:
    # spec: PIPE-GATES-R031
    cited = set(CITED.findall(FILE.read_text(encoding="utf-8")))
    assert cited
    missing = sorted(path for path in cited if not (ROOT / path).exists())
    assert missing == []


def test_constitution_names_nothing_private() -> None:
    # spec: PIPE-GATES-R031
    for path in (FILE, TEMPLATE):
        assert PRIVATE.findall(path.read_text(encoding="utf-8")) == [], path.name


def test_generated_sections_match_the_file() -> None:
    # spec: PIPE-GATES-R032
    text = FILE.read_text(encoding="utf-8")
    assert constitution.render(ROOT, text) == text


def test_check_fails_on_a_stale_file(tmp_path, capsys) -> None:
    # spec: PIPE-GATES-R032
    stale = tmp_path / "constitution.md"
    text = FILE.read_text(encoding="utf-8")
    stale.write_text(
        text.replace("| Cyclomatic complexity per function | 10 |", "| Cyclomatic complexity per function | 99 |")
    )
    before = stale.read_text(encoding="utf-8")
    assert before != text
    assert constitution.main(["--check", "--file", str(stale)]) == 1
    assert stale.read_text(encoding="utf-8") == before
    assert "out of date" in capsys.readouterr().err
    assert constitution.main(["--file", str(stale)]) == 0
    assert stale.read_text(encoding="utf-8") == text
    assert constitution.main(["--check", "--file", str(stale)]) == 0


def test_unknown_hook_id_fails_the_render() -> None:
    # spec: PIPE-GATES-R032
    text = "<!-- generated:begin constitution hooks: no-such-hook -->\n<!-- generated:end -->\n"
    with pytest.raises(SystemExit, match="no-such-hook"):
        constitution.render(ROOT, text)


def test_precommit_runs_the_check() -> None:
    # spec: PIPE-GATES-R032
    config = yaml.safe_load((ROOT / ".config" / "pre-commit.yaml").read_text(encoding="utf-8"))
    local = {hook["id"]: hook for repo in config["repos"] if repo["repo"] == "local" for hook in repo["hooks"]}
    assert local["constitution"]["entry"].endswith("scripts/constitution.py --check")


def test_repository_template_inherits_the_current_version() -> None:
    # spec: PIPE-GATES-R033
    version = VERSION.search(FILE.read_text(encoding="utf-8"))
    assert version is not None
    template = TEMPLATE.read_text(encoding="utf-8")
    assert f"**Inherits**: organization constitution v{version.group(1)}" in template
    assert "https://github.com/Knuckles-Team/pipelines/blob/main/.specify/memory/constitution.md" in template
    assert "## Repository articles" in template and "## Repository limits" in template


def test_the_naming_article_is_traced_and_the_version_is_current() -> None:
    # spec: PIPE-GATES-R040
    text = FILE.read_text(encoding="utf-8")
    article = dict(_bodies())["XXII. Names, titles and artifact placement"]
    assert "constitution hooks: spec-standard, spec-templates" in article
    for rule in ("lower-case kebab-case", "no numeric prefix", "<PREFIX>-R<n>", "sentence case", "ends with a period"):
        assert rule in article
    assert "specs/<family>/plan.md" in article and "`.specify/templates/`" in article
    version = VERSION.search(text)
    assert version is not None and tuple(map(int, version.group(1).split("."))) >= (1, 5, 0)


def test_the_release_article_and_isolation_flow_are_stated() -> None:
    # spec: PIPE-GATES-R040
    text = FILE.read_text(encoding="utf-8")
    article = dict(_bodies())["XXIII. Versioning and release"]
    assert "constitution hooks: version-agreement, bump-files-retired, project-version-sync, release-standard" in article
    for rule in ("autoversioner", "bump-files-retired", "`v*` tag push", "PIPE-RELEASE bundle rows"):
        assert rule in article
    workflow = text.split("## Development Workflow", 1)[1].split("## Governance", 1)[0]
    for rule in ("one linked worktree", "Never stash", "Stage explicit paths", "Hooks always run", "auto-merge"):
        assert rule.lower() in workflow.lower()


def test_the_completeness_article_is_traced() -> None:
    # spec: PIPE-GATES-R045
    article = dict(_bodies())["XXIV. Specifications are complete enough to implement without assumptions"]
    assert "constitution hooks: spec-standard" in article
    for rule in ("production caller chain", "`Shape:` sentence", 'no "TBD"', "real gate thresholds"):
        assert rule in article


def test_transport_parity_defect_discipline_and_hygiene_are_stated() -> None:
    # spec: PIPE-GATES-R040
    text = FILE.read_text(encoding="utf-8")
    bodies = dict(_bodies())
    connectors = bodies["IX. Connectors depend on the SDK and are called through arbora"]
    for rule in ("one wiring path", "only supplies the credential", "without authentication", "explicit confirmation"):
        assert rule in connectors
    defects = bodies["XXVI. Defects are reproduced, fixed at the root and proved over the real protocol"]
    for rule in ("real client over the real transport", "shared SDK first", "regression test", "real platform"):
        assert rule in defects
    assert "A leftover worktree is a defect." in text
    assert "EG-STE" not in text


def test_the_dependency_article_is_traced() -> None:
    # spec: PIPE-GATES-R040
    article = dict(_bodies())["XXVII. Dependencies track the latest release"]
    assert "constitution hooks: uv-lock-check, supply-chain, dependency-readiness" in article
    for rule in ("latest published release", "refreshes its lock", "pre-release is never a floor", "recorded blocker"):
        assert rule in article


def test_the_merge_and_release_article_is_traced() -> None:
    # spec: PIPE-GATES-R040
    article = dict(_bodies())["XXVIII. Merges and releases are gated"]
    for rule in (
        "requires the single check `CI required`",
        "only where `CI required` is required",
        "never carries a CI-skip marker",
    ):
        assert rule in article
    for rule in ("`v*` tag on a green `main` commit", "Only the owner account merges"):
        assert rule in article
    assert article.count("*Why*:") == 7 and article.count("*Gate*:") == 7


def test_the_delivery_practice_reference_is_linked() -> None:
    # spec: PIPE-GATES-R068
    text = FILE.read_text(encoding="utf-8")
    workflow = text.split("## Development Workflow", 1)[1].split("## Governance", 1)[0]
    assert "reference/delivery-practice.md" in workflow
    assert (ROOT / "reference/delivery-practice.md").exists()
    for rule in ("never reuse a merged branch", "hold an order-dependent pair", "report only what ran"):
        assert rule in workflow.lower()


def test_the_checks_article_is_traced() -> None:
    # spec: PIPE-GATES-R068
    text = FILE.read_text(encoding="utf-8")
    article = dict(_bodies())["XXIX. Checks tell the truth"]
    assert "constitution hooks: workflow-step-honesty" in article
    for rule in ("; true", "|| true", "zero test suites", "planted violation"):
        assert rule in article
    version = VERSION.search(text)
    assert version is not None and tuple(map(int, version.group(1).split("."))) >= (1, 6, 0)
    merges = dict(_bodies())["XXVIII. Merges and releases are gated"]
    for rule in ("`hold` label", "merged branch is never reused"):
        assert rule in merges


def test_the_platform_article_is_traced() -> None:
    # spec: PIPE-GATES-R069
    article = dict(_bodies())["XXX. Every release supports three operating systems on two architectures"]
    assert "constitution hooks: source-path-portability" in article
    for rule in ("Linux, macOS and Windows", "x86_64 and arm64", "all six targets", "recorded blocker"):
        assert rule in article


def test_the_state_machine_article_is_traced() -> None:
    # spec: PIPE-GATES-R085
    text = FILE.read_text(encoding="utf-8")
    article = dict(_bodies())["XXXI. Lifecycle is an explicit state machine"]
    for rule in (
        "closed set of states",
        "One transition function per machine",
        "typed error",
        "persisted as one field",
        "nullable timestamps",
        "roll up to the core",
        "refusal of each illegal one",
    ):
        assert rule in article
    version = VERSION.search(text)
    assert version is not None and tuple(map(int, version.group(1).split("."))) >= (1, 8, 0)
    assert "version 1.14.0" in TEMPLATE.read_text(encoding="utf-8")


def test_the_design_principles_are_in_articles_xi_and_xxv() -> None:
    # spec: PIPE-GATES-R087
    bodies = dict(_bodies())
    simple = bodies["XI. Code stays small, simple and unduplicated"]
    for rule in (
        "changes together lives together",
        "Interfaces are deep",
        "no hidden global state",
        "speculative generality",
        "special cases",
    ):
        assert rule in simple
    modular = bodies["XXV. Small, modular units"]
    for rule in ("toward the code that changes less", "never on its internals"):
        assert rule in modular
    assert "configuration only" in dict(_bodies())["I. One owner per concept"]


def test_the_secret_article_forbids_secrets_in_served_responses() -> None:
    # spec: PIPE-GATES-R098
    text = FILE.read_text(encoding="utf-8")
    article = dict(_bodies())["XX. Secrets are never traced or logged"]
    assert "constitution hooks: secrets, security-sanitizer, secret-history, secret-fields" in article
    for rule in (
        "A served response never carries credential material",
        "redacted at the connector's model layer, by default",
        "returns it once, in a field annotated as secret-bearing",
        "Logs, traces, error messages and evidence files",
        "never prints an environment",
        "is rotated at its issuer",
    ):
        assert rule in article, rule
    version = VERSION.search(text)
    assert version is not None and tuple(map(int, version.group(1).split("."))) >= (1, 9, 0)


def test_the_written_text_article_requires_self_evident_text() -> None:
    # spec: PIPE-GATES-R099
    text = FILE.read_text(encoding="utf-8")
    article = dict(_bodies())["XXXII. Written text is self-evident"]
    for rule in (
        "outside reader or a fresh agent",
        "what changed, why, the behaviour impact and how it was verified",
        "hostname",
        "local filesystem path",
        "private handoff document",
        "one-line meaning",
        "already failing before the change",
    ):
        assert rule in article
    version = VERSION.search(text)
    assert version is not None and tuple(map(int, version.group(1).split("."))) >= (1, 10, 0)


def test_the_ontology_iri_article_is_traced() -> None:
    # spec: PIPE-GATES-R101
    text = FILE.read_text(encoding="utf-8")
    article = dict(_bodies())["XXXIII. Ontology IRIs live under one base"]
    for rule in (
        "https://knuckles-team.github.io/ontology/<module>#",
        "never for a product, repository or package",
        "carries no version",
        "owl:versionIRI",
        "defined once",
        "Standard vocabularies",
        "stays a separate module",
    ):
        assert rule in article
    version = VERSION.search(text)
    assert version is not None and tuple(map(int, version.group(1).split("."))) >= (1, 12, 0)
    assert "version 1.14.0" in TEMPLATE.read_text(encoding="utf-8")


def test_the_system_design_article_is_traced() -> None:
    # spec: PIPE-GATES-R108
    text = FILE.read_text(encoding="utf-8")
    article = dict(_bodies())["XXXIV. Systems scale out and fail small"]
    for rule in (
        "peak request rate",
        "stateless between requests",
        "deletes the cached key",
        "single flight",
        "reads its own write",
        "consistent hashing",
        "idempotency key",
        "dead-letter queue",
        "Every call has a timeout",
        "exponential backoff and random jitter",
        "token bucket",
        "circuit breaker",
    ):
        assert rule in article
    version = VERSION.search(text)
    assert version is not None and tuple(map(int, version.group(1).split("."))) >= (1, 14, 0)
    assert "version 1.14.0" in TEMPLATE.read_text(encoding="utf-8")
