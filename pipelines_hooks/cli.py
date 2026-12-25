"""``pipelines-hook <gate> [args]``: the single entry point of every shared hook."""

from __future__ import annotations

import importlib
import sys
from collections.abc import Sequence

from pipelines_hooks.cli_env import in_ci
from pipelines_hooks.core.errors import CannotRun, Unavailable
from pipelines_hooks.core.settings import setting

#: Hook id -> module exposing ``main(argv: list[str]) -> int``.
GATES: dict[str, str] = {
    "validate": "pipelines_hooks.validation.cli",
    "export-version": "pipelines_hooks.validation.export_version",
    "dependency-readiness": "pipelines_hooks.release.dependency_readiness",
    "packaging-roles": "pipelines_hooks.release.packaging_roles",
    "release-phases": "pipelines_hooks.release.phases",
    "harness-bundles-untracked": "pipelines_hooks.release.harness_bundles",
    "upgrade-test": "pipelines_hooks.release.upgrade_test",
    "consumer-gate": "pipelines_hooks.release.consumer_gate",
    "candidate-sandbox": "pipelines_hooks.release.candidate_sandbox",
    "role-closure": "pipelines_hooks.release.role_closure",
    "complexity": "pipelines_hooks.complexity.gate",
    "kiss-staged": "pipelines_hooks.kiss.staged",
    "kiss-census": "pipelines_hooks.kiss.census",
    "dupehound-changed": "pipelines_hooks.clones.dupehound_gate",
    "jscpd-differential": "pipelines_hooks.clones.jscpd_gate",
    "jscpd-census": "pipelines_hooks.clones.jscpd_census",
    "scanner-versions": "pipelines_hooks.core.versions_gate",
    "secret-history": "pipelines_hooks.security.secret_history",
    "security-sanitizer": "pipelines_hooks.security.sanitizer",
    "tracked-privacy": "pipelines_hooks.privacy.gate",
    "commit-identity": "pipelines_hooks.identity.commit_gate",
    "commit-identity-range": "pipelines_hooks.identity.range_gate",
    "supply-chain": "pipelines_hooks.supply_chain.gate",
    "version-agreement": "pipelines_hooks.release.version_agreement",
    "bump-files-retired": "pipelines_hooks.release.bump_files_retired",
    "project-version-sync": "pipelines_hooks.release.project_version",
    "root-hygiene": "pipelines_hooks.hygiene.root",
    "gitignore-convergence": "pipelines_hooks.hygiene.gitignore",
    "sprawl": "pipelines_hooks.hygiene.sprawl",
    "pre-commit-patch-safety": "pipelines_hooks.hygiene.patch_safety",
    "mermaid": "pipelines_hooks.hygiene.mermaid",
    "lockfile-version-mirrors": "pipelines_hooks.hygiene.lockfile_version_mirrors",
    "coupling": "pipelines_hooks.code.coupling",
    "coverage-decrease": "pipelines_hooks.code.coverage_decrease",
    "wire-rename": "pipelines_hooks.code.wire_rename",
    "environment-config-only": "pipelines_hooks.code.environment_config_only",
    "uv-lock-check": "pipelines_hooks.hygiene.uv_lock",
    "connector-name": "pipelines_hooks.hygiene.connector_name",
    "connector-graphql": "pipelines_hooks.hygiene.connector_graphql",
    "sdk-conformance": "pipelines_hooks.hygiene.sdk_conformance",
    "connector-surface-audit": "pipelines_hooks.hygiene.connector_surface",
    "connector-ontology-map": "pipelines_hooks.hygiene.ontology_orphan_map",
    "agent-contract": "pipelines_hooks.hygiene.agent_contract",
    "lean-boundary": "pipelines_hooks.hygiene.lean_boundary",
    "pr-text": "pipelines_hooks.hygiene.pr_text",
    "ontology-iri": "pipelines_hooks.hygiene.ontology_iri",
    "release-standard": "pipelines_hooks.hygiene.release_standard",
    "config-inventory": "pipelines_hooks.hygiene.config_inventory",
    "env-documentation": "pipelines_hooks.docs.env_documentation",
    "tool-mapping": "pipelines_hooks.docs.tool_mapping",
    "readme-header": "pipelines_hooks.docs.readme_header",
    "front-door-header": "pipelines_hooks.docs.front_door_header",
    "image-theme": "pipelines_hooks.docs.image_theme",
    "guide-migration": "pipelines_hooks.docs.guide_migration",
    "deployment-docs": "pipelines_hooks.docs.deployment_docs",
    "ontology-governance": "pipelines_hooks.docs.ontology_governance",
    "spec-artifact-schema": "pipelines_hooks.specs.artifact_schema",
    "lint-type": "pipelines_hooks.code.lint_type",
    "repository-validation": "pipelines_hooks.code.repository_validation",
    "no-legacy-concepts": "pipelines_hooks.code.no_legacy_concepts",
    "no-stub": "pipelines_hooks.code.no_stub",
    "state-machine-shape": "pipelines_hooks.code.state_machine",
    "state-machine-census": "pipelines_hooks.code.state_machine_census",
    "stubs": "pipelines_hooks.code.stubs",
    "swallowed-errors": "pipelines_hooks.code.swallowed_gate",
    "workflow-step-honesty": "pipelines_hooks.code.workflow_step_honesty",
    "event-loop-blocking": "pipelines_hooks.code.event_loop_gate",
    "import-cycles": "pipelines_hooks.code.import_cycles",
    "env-sprawl": "pipelines_hooks.code.env_sprawl",
    "stdout-writes": "pipelines_hooks.code.stdout_writes",
    "mutation-gaps": "pipelines_hooks.code.mutation_gaps",
    "test-quality": "pipelines_hooks.code.test_quality",
    "sql-interpolation": "pipelines_hooks.code.sql_interpolation",
    "select-star": "pipelines_hooks.code.select_star",
    "public-surface": "pipelines_hooks.docs.public_surface",
    "changelog": "pipelines_hooks.docs.changelog",
    "readme-deploy-block": "pipelines_hooks.docs.readme_deploy",
    "skill-grade": "pipelines_hooks.docs.skill_grade",
    "source-path-portability": "pipelines_hooks.hygiene.path_portability",
    "prompt-format": "pipelines_hooks.prompt_format",
    "test-layout": "pipelines_hooks.ci_replica.test_layout",
    "spec-decomposition": "pipelines_hooks.specs.decomposition",
    "spec-standard": "pipelines_hooks.specs.standard",
    "ingest-worker-policy": "pipelines_hooks.specs.worker_policy",
    "plan-conformance": "pipelines_hooks.specs.plan_conformance",
    "contract-coverage": "pipelines_hooks.specs.contracts",
    "spec-glossary": "pipelines_hooks.specs.glossary",
    "spec-id-index": "pipelines_hooks.specs.id_index",
    "npm-tag-version": "pipelines_hooks.release.npm_tag_version",
    "reproducible-build": "pipelines_hooks.release.reproducible_build",
    "release-publish": "pipelines_hooks.release.publish",
    "release-packages": "pipelines_hooks.release.declared_packages",
    "spec-artifacts": "pipelines_hooks.specs.spec_bundle",
    "capability-coverage": "pipelines_hooks.specs.capability_inventory",
    "ste-staged": "pipelines_hooks.ste.staged",
    "ste-census": "pipelines_hooks.ste.census",
    "ste-staleness-staged": "pipelines_hooks.ste.staleness_staged",
    "ste-staleness-census": "pipelines_hooks.ste.staleness_census",
    "pr-test-scope": "pipelines_hooks.ci_replica.test_scope",
    "change-scope": "pipelines_hooks.ci_replica.change_scope",
    "fast-tests": "pipelines_hooks.ci_replica.fast_tests",
    "spec-status": "pipelines_hooks.specs.status",
    "spec-graph-laws": "pipelines_hooks.specs.graph_laws",
    "formal-proofs": "pipelines_hooks.formal.gate",
    "states-agree": "pipelines_hooks.specs.states_agree",
    "spec-prefix-rename": "pipelines_hooks.specs.prefix_rename",
    "spec-bind-suggest": "pipelines_hooks.specs.bind_suggest",
    "spec-trailers": "pipelines_hooks.specs.trailers",
    "spec-release": "pipelines_hooks.specs.release_rows",
    "spec-templates": "pipelines_hooks.specs.templates_sync",
    "design-tokens": "pipelines_hooks.design.tokens",
    "gate-set": "pipelines_hooks.gate_runner",
    "warm-slots": "pipelines_hooks.ci.warm_slots.cli",
    "warm-slot-definition": "pipelines_hooks.ci.warm_slots.definition",
    "warm-slot-routing": "pipelines_hooks.ci.warm_slots.routing",
    "connector-standard": "pipelines_hooks.connector.standard",
    "connector-effects": "pipelines_hooks.connector.effects",
    "connector-pack-import": "pipelines_hooks.connector.pack_import",
    "install-names": "pipelines_hooks.docs.install_names",
    "secret-fields": "pipelines_hooks.connector.secret_fields",
    "crates-io-only": "pipelines_hooks.rust.crates_io_only",
    "rustfmt-scope": "pipelines_hooks.rust.rustfmt_scope",
    "cargo-advisories": "pipelines_hooks.rust.cargo_advisories",
    "run-check": "pipelines_hooks.results.run_check",
    "mcp-first-try": "pipelines_hooks.mcp_first_try.gate",
    "result-lookup": "pipelines_hooks.results.result_lookup",
    "result-record": "pipelines_hooks.results.result_record",
    "result-prune": "pipelines_hooks.results.result_prune",
    "stage-time": "pipelines_hooks.results.stage_time",
    "stage-budget": "pipelines_hooks.results.stage_budget",
}

#: The runner and its companions are not gates: they never go through the result store themselves.
RESULT_COMMANDS = frozenset(
    {"run-check", "result-lookup", "result-record", "result-prune", "stage-time", "stage-budget"}
)

#: Grouped checks of the gate standard (reference/gate-standard.md): one hook id
#: runs its member gates in order, with each member's default arguments.
GROUPS: dict[str, tuple[str, ...]] = {
    "secrets": ("security-sanitizer", "secret-history", "tracked-privacy", "commit-identity", "commit-identity-range"),
    "spec": (
        "spec-standard",
        "ingest-worker-policy",
        "plan-conformance",
        "contract-coverage",
        "spec-decomposition",
        "spec-status",
        "spec-graph-laws",
        "spec-trailers",
    ),
}

#: Group members that check a commit range. They run only when a range is
#: known (``PRE_COMMIT_FROM_REF``: a push, or CI's ``--from-ref``); at the
#: commit stage the unpublished range is not yet defined.
RANGE_MEMBERS = frozenset({"secret-history", "commit-identity-range", "spec-trailers"})

#: ``pipelines-hook spec new``, ``spec add-row`` and ``spec parts`` write or list spec structure; they are no gate.
SCAFFOLD_COMMANDS = frozenset({"new", "add-row", "parts"})

#: Standard names that are another name for one existing gate.
ALIASES: dict[str, str] = {"tests-fast": "fast-tests"}


def invoke_gate(gate: str, argv: Sequence[str]) -> tuple[int, bool]:
    """Run one gate once: its exit status and whether it is a verdict (a skipped gate is not one)."""
    module = importlib.import_module(GATES[gate])
    try:
        return int(module.main(list(argv))), True
    except Unavailable as exc:
        if in_ci():
            print(f"{gate}: CANNOT RUN: {exc}", file=sys.stderr)
            return 2, True
        print(f"SKIPPED ({gate}): {exc}; run {exc.remedy}", file=sys.stderr)
        return 0, False
    except CannotRun as exc:
        print(f"{gate}: CANNOT RUN: {exc}", file=sys.stderr)
        return 2, True


def run_gate(gate: str, argv: Sequence[str]) -> int:
    """Run one gate, mapping :class:`CannotRun` to exit status 2.

    A missing prerequisite (:class:`Unavailable`) fails closed only in CI;
    locally it is reported as skipped with the command that installs it.
    A gate with a declaration in ``.config/check-inputs.toml`` (or a bundled one)
    is satisfied from a trusted green result of its declared inputs when one
    exists (PIPE-GATES-R110.5).
    """
    if gate in RESULT_COMMANDS:
        return invoke_gate(gate, argv)[0]
    from pipelines_hooks.results.hook_reuse import run_reusing

    try:
        return run_reusing(gate, argv, lambda: invoke_gate(gate, argv))[0]
    except CannotRun as exc:
        print(f"{gate}: CANNOT RUN: {exc}", file=sys.stderr)
        return 2


def run_group(group: str, argv: Sequence[str]) -> int:
    """Run every member gate of one grouped check; the worst exit status wins.

    Members named in pre-commit's ``SKIP`` list are skipped, so a caller can
    still drop one member (for example ``spec-trailers`` on a main push).
    Range members run only when a range is known (:data:`RANGE_MEMBERS`).
    """
    if argv:
        print(f"{group}: CANNOT RUN: a grouped check takes no arguments ({' '.join(argv)})", file=sys.stderr)
        return 2
    skipped = {name.strip() for name in setting("SKIP").split(",") if name.strip()}
    status = 0
    for gate in GROUPS[group]:
        if gate in skipped:
            print(f"{group}: {gate} skipped (SKIP)")
            continue
        if gate in RANGE_MEMBERS and not setting("PRE_COMMIT_FROM_REF"):
            print(f"{group}: {gate} runs at push (no commit range at this stage)")
            continue
        status = max(status, run_gate(gate, []))
    return status


def _usage() -> int:
    print("usage: pipelines-hook <gate> [args]; gates:", file=sys.stderr)
    for name in sorted({*GATES, *GROUPS, *ALIASES}):
        print(f"  {name}", file=sys.stderr)
    return 2


def _version() -> int:
    """``pipelines-hook <version> <source digest>``: a declared command that folds the gates' code into a key."""
    from importlib.metadata import PackageNotFoundError, version

    from pipelines_hooks.results.code_digest import package_digest

    try:
        release = version("pipelines-hooks")
    except PackageNotFoundError:
        release = "unknown"
    print(f"pipelines-hook {release} {package_digest().removeprefix('sha256:')[:16]}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments:
        return _usage()
    if arguments == ["--version"]:
        return _version()
    name, rest = ALIASES.get(arguments[0], arguments[0]), arguments[1:]
    if name == "spec" and rest and rest[0] in SCAFFOLD_COMMANDS:
        from pipelines_hooks.specs import scaffold

        return scaffold.main(rest)
    if name in GROUPS:
        return run_group(name, rest)
    if name not in GATES:
        return _usage()
    return run_gate(name, rest)


if __name__ == "__main__":
    raise SystemExit(main())
