"""The only module that reads the process environment.

Gates never call ``os.environ`` directly (the env-sprawl gate enforces this for
the package); every process-level override is read here, by name, so the full
set of variables the hooks honour is visible in one place.
"""

from __future__ import annotations

import os

#: Every environment variable a gate reads, with what it controls.
KNOWN_SETTINGS = {
    "GITHUB_OUTPUT": "GitHub Actions step-output file that change-scope appends to",
    "CCCC_BIN": "path of the pinned cccc binary",
    "KISS_BIN": "path of the pinned kiss binary",
    "DUPEHOUND_BIN": "path of the pinned dupehound binary",
    "JSCPD_BIN": "path of the pinned jscpd binary",
    "CX_DUP_BASE_REF": "base revision of the clone gates in CI",
    "PRE_COMMIT_FROM_REF": "remote revision of the range pre-commit is pushing",
    "PRE_COMMIT_REMOTE_NAME": "remote pre-commit is pushing to; set only for a push",
    "PRE_COMMIT_HOME": "pre-commit cache directory (patch-safety)",
    "XDG_CACHE_HOME": "cache root used when PRE_COMMIT_HOME is unset",
    "XDG_DATA_HOME": "data-dir home; the formal provisioning installs the pinned toolchain under its elan home",
    "FORMAL_ELAN_HOME": "elan home the formal mechanism discovers and installs the pinned toolchain under first",
    "ELAN_HOME": "elan home the formal mechanism discovers when FORMAL_ELAN_HOME is unset",
    "AGENT_UTILITIES_PRIVACY_IDENTIFIERS": "declared identities for tracked-privacy",
    "COMMIT_IDENTITY_ALLOWLIST": "path of the configured commit-identity allowlist JSON",
    "GITHUB_EVENT_NAME": "GitHub Actions event name (CI comparison and fork exemption)",
    "GITHUB_EVENT_PATH": "path of the GitHub Actions event payload (CI comparison and fork exemption)",
    "GITHUB_REF": "GitHub Actions ref (pull-request merge ref detection)",
    "USER": "ambient account name (tracked-privacy)",
    "LOGNAME": "ambient account name (tracked-privacy)",
    "USERNAME": "ambient account name (tracked-privacy)",
    "CI": "set by CI runners: a missing tool or sibling checkout fails closed (exit 2)",
    "SKIP": "pre-commit SKIP list; a grouped check skips the member gates it names",
    "GITHUB_TOKEN": "GitHub API token that raises the rate limit of spec-id-index",
    "PIPELINES_SPEC_ID_INDEX": "path of the cross-repo spec ID index plan-conformance resolves foreign IDs against",
    "PIPELINES_ARBORA_ENDPOINT": "base URL of the arbora HTTP API that verdicts and states publish to; empty skips the publish",
    "PIPELINES_ARBORA_TOKEN": "bearer token for the arbora HTTP API (never logged)",
    "GITHUB_ACTIONS": "set by GitHub Actions",
    "GITHUB_REPOSITORY": "GitHub Actions repository name, the repository of published records",
    "GITHUB_SHA": "GitHub Actions commit, the revision of published records",
    "PIPELINES_SPEC_STATUS_ENDPOINT": "URL of the served spec.status answer spec-status compares generated state with (unset: no comparison)",
    "PIPELINES_SPEC_CONSUMERS": "checkouts of repositories that import the judged package, path-separated, for caller chains",
    "PIPELINES_RESULT_REUSE": "0 runs every declared check even when a trusted green result exists (PIPE-GATES-R110.3)",
    "GITHUB_STEP_SUMMARY": "GitHub Actions step-summary file that run-check and stage-budget append their totals to",
    "PLAYWRIGHT_BROWSERS_PATH": "directory of the playwright-managed browsers the browser search reads first",
    "CI_CACHE_ROOT": "persistent cache directory of a self-hosted runner; the browser search reads its ms-playwright directory",
    "PIPELINES_WORKSPACE_ROOT": "root of the operator's multi-repository workspace (default ~/workspace)",
}


def setting(name: str, default: str = "") -> str:
    """The stripped value of one known variable, or ``default``."""
    if name not in KNOWN_SETTINGS:
        raise KeyError(f"undeclared setting {name!r}")
    return (os.environ.get(name) or default).strip()


def process_environment() -> dict[str, str]:
    """A copy of the environment, for handing to a child process."""
    return dict(os.environ)


def declared_environment(name: str) -> str:
    """The value of a variable a check declares as one of its inputs (PIPE-GATES-R110.2); empty when unset."""
    return os.environ.get(name, "")
