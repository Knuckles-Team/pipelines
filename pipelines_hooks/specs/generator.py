"""Compute every spec's status document (SPEC-STATUS-LIFECYCLE.md Sec1-4).

A pure function of git history, requirements.md, the test tree, the frozen
``.config/spec-legacy-landings.json`` and the committed proof registry
(``formal/proof-registry.json``): no build, no network, nothing committed.
``status.json`` (schema_version 2) is read-time output, never tracked.

A formal row (one carrying a ``Formal:`` clause, PIPE-CONNSPEC-R191) reaches
VERIFIED only while its theorem's proof check is recorded against the current
content hash; a stale or missing check downgrades the row (PIPE-CONNSPEC-R191.2).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import git_text
from pipelines_hooks.formal.proofs import PROOFS
from pipelines_hooks.formal.registry import load_registry, proof_current
from pipelines_hooks.formal.toolchain import PinError, load_pin
from pipelines_hooks.specs.aliases import canonical_lists, canonical_sets, load_aliases
from pipelines_hooks.specs.bindings import test_bindings
from pipelines_hooks.specs.caller_chain import Verdict, hold_back
from pipelines_hooks.specs.caller_index import Tree
from pipelines_hooks.specs.consumers import checkouts
from pipelines_hooks.specs.formal_field import theorem_of
from pipelines_hooks.specs.git_log import checked_attributions, landing_commits, reachable_shas, reverted_shas
from pipelines_hooks.specs.legacy import legacy_landings
from pipelines_hooks.specs.records import build_record, mentioned_tokens
from pipelines_hooks.specs.reopen import cancelled_landings
from pipelines_hooks.specs.repository_identity import canonical_owner, repository_owner
from pipelines_hooks.specs.requirements_doc import Row, parse_rows
from pipelines_hooks.specs.rollup import apply_rollup, has_children, overall_state
from pipelines_hooks.specs.standard import check_title

SCHEMA_VERSION = 2


class Evidence(NamedTuple):
    """Everything a requirement row's delivery state is computed from."""

    landed_by: dict[str, set[str]]
    tested_by: dict[str, list[str]]
    legacy_by: dict[str, list[str]]
    #: Theorem -> whether its proof check is recorded against the current content
    #: (PIPE-CONNSPEC-R191.2); a formal row reaches VERIFIED only on a current check.
    proof_by: dict[str, bool]


LEGACY_FILE = ".config/spec-legacy-landings.json"


def render(document: dict) -> str:
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def _load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CannotRun(f"{path}: not valid JSON ({exc})") from exc
    return loaded if isinstance(loaded, dict) else {}


def _legacy_document(repo: Path) -> dict:
    """Frozen pre-trailer landings as a status-shaped document (``{id: [sha, ...]}`` on disk)."""
    frozen = _load_json(repo / LEGACY_FILE)
    return {"requirements": [{"id": rid, "landed_in": shas} for rid, shas in sorted(frozen.items())]}


def _requirement_state(rid: str, evidence: Evidence) -> tuple[list[str], list[str]]:
    landed = sorted(evidence.landed_by.get(rid, set()) | set(evidence.legacy_by.get(rid, [])))
    tests = sorted(set(evidence.tested_by.get(rid, [])))
    return landed, tests


def _proof_evidence(repo: Path) -> dict[str, bool]:
    """Theorem -> whether its proof check is recorded against the current content.

    Reads the committed proof registry and the toolchain pin. An absent,
    unreadable or drifted registry/pin leaves every formal row without a
    current check, so a formal row is never verified on a stale proof
    (PIPE-CONNSPEC-R191.2); it never raises, because a missing check is a
    downgrade, not an error.
    """
    try:
        registry = load_registry(repo)
        pin = load_pin(repo)
        return {unit.theorem: proof_current(repo, registry, unit, pin.digest) for unit in PROOFS}
    except (PinError, ValueError, OSError):
        return {}


def _row_theorem(row: Row) -> str:
    """The theorem reference a row's formal field names; ``""`` when it holds none or a malformed field."""
    if not row.formal:
        return ""
    return theorem_of(row.formal[0]) or ""


def _spec_document(
    spec_dir: Path, *, rows: list[Row], evidence: Evidence, owner: str, tree: Tree, findings: dict[str, Verdict]
) -> dict:
    ids = [row.id for row in rows]
    records: dict[str, dict[str, object]] = {}
    for row in rows:
        landed, tests = _requirement_state(row.id, evidence)
        records[row.id] = build_record(row, landed, tests, evidence.proof_by.get(_row_theorem(row), False))
    # A parent takes its state from its children, so only leaf rows are judged by their own chain.
    live = [row.id for row in rows if row.retired_reason is None]
    leaves = {row.id: row.chain for row in rows if not has_children(row.id, live)}
    findings.update(hold_back(tree, owner.rsplit("/", 1)[-1], leaves, {rid: records[rid] for rid in leaves}))
    state = {rid: str(record["delivery_state"]) for rid, record in records.items()}
    apply_rollup(ids, state, records)
    return {
        "schema_version": SCHEMA_VERSION,
        "spec_id": check_title(spec_dir)[0] or spec_dir.name,
        "owner_repo": owner,
        "delivery_state": overall_state(state),
        "requirement_ids": ids,
        "requirements": [records[rid] for rid in ids],
    }


def live_resolver(on_head: set[str], reverted: set[str]) -> Callable[[str], str | None]:
    """Map a recorded full SHA or SHA prefix to a reachable, non-reverted full SHA."""
    by_prefix = {sha[:12]: sha for sha in on_head}

    def resolve(recorded: str) -> str | None:
        full = recorded if recorded in on_head else by_prefix.get(recorded[:12]) if len(recorded) >= 12 else None
        return full if full and full not in reverted else None

    return resolve


def _history_evidence(
    repo: Path, head: str, aliases: dict[str, str]
) -> tuple[dict[str, set[str]], dict[str, list[str]]]:
    """Trailer landings and test bindings, keyed by canonical requirement ID."""
    landed = mentioned_tokens(landing_commits(repo, head))
    bound = test_bindings(repo)
    for rid, sha in checked_attributions(repo, head, bound)[0].items():
        landed.setdefault(rid, set()).add(sha)
    return canonical_sets(landed, aliases), canonical_lists(bound, aliases)


_CACHE: dict[tuple[str, str], dict[Path, dict]] = {}


def computed(repo: Path, head: str = "HEAD") -> dict[Path, dict]:
    """:func:`generate`, memoized per process for gates that read status within one run."""
    key = (str(repo.resolve()), head)
    if key not in _CACHE:
        _CACHE[key] = generate(repo, head)
    return _CACHE[key]


def _history_is_cut(repo: Path, head: str) -> bool:
    """True when a shallow boundary lies in ``head``'s own history.

    A shallow repository whose recorded boundaries sit only on other branches (stale
    entries left by earlier depth-limited fetches) still has complete history for
    ``head``; refusing it would hide every row of a repository that is in fact whole.
    """
    if git_text(repo, ("rev-parse", "--is-shallow-repository")).strip() != "true":
        return False
    shallow_file = git_text(repo, ("rev-parse", "--git-path", "shallow")).strip()
    path = Path(shallow_file) if Path(shallow_file).is_absolute() else repo / shallow_file
    try:
        boundaries = path.read_text(encoding="utf-8").split()
    except OSError:
        return True
    reachable = set(git_text(repo, ("rev-list", head)).split())
    return any(sha in reachable for sha in boundaries)


def generate(
    repo: Path, head: str, consumers: tuple[Path, ...] = (), findings: dict[str, Verdict] | None = None
) -> dict[Path, dict]:
    """``specs/<dir>/status.json`` path -> computed document for every authored spec.

    What the caller-chain check found is put into ``findings``, never into a document: documents are published.
    """
    requirements_paths = sorted(repo.glob("specs/*/requirements.md"))
    if not requirements_paths:
        return {}
    if _history_is_cut(repo, head):
        raise CannotRun(
            "spec-status needs complete Git history to validate landing receipts; "
            "fetch full history (git fetch --unshallow or checkout fetch-depth: 0)"
        )
    aliases = load_aliases(repo)
    landed_by, tested_by = _history_evidence(repo, head, aliases)
    reverted = reverted_shas(repo, head)
    resolve = live_resolver(reachable_shas(repo, head), reverted)
    legacy_by = canonical_lists(legacy_landings(_legacy_document(repo), resolve), aliases)
    for rid, cancelled in canonical_sets(cancelled_landings(repo, head, reverted), aliases).items():
        landed_by[rid] = landed_by.get(rid, set()) - cancelled
        legacy_by[rid] = [sha for sha in legacy_by.get(rid, []) if sha not in cancelled]
    evidence = Evidence(landed_by, tested_by, legacy_by, _proof_evidence(repo))
    owner = repository_owner(repo) or canonical_owner(repo.resolve().name) or repo.resolve().name
    tree = Tree(repo, consumers)
    findings = {} if findings is None else findings
    result: dict[Path, dict] = {}
    for requirements_path in requirements_paths:
        spec_dir = requirements_path.parent
        rows = parse_rows(requirements_path.read_text(encoding="utf-8"))
        result[spec_dir / "status.json"] = _spec_document(
            spec_dir, rows=rows, evidence=evidence, owner=owner, tree=tree, findings=findings
        )
    return result


def freeze_legacy(repo: Path, head: str) -> int:
    """Cutover: write the landings tracked status.json files carry that trailers do not.

    Reads the committed copies (``git show HEAD:``), so it works before they are deleted.
    """
    aliases = load_aliases(repo)
    landed_by, _ = _history_evidence(repo, head, aliases)
    resolve = live_resolver(reachable_shas(repo, head), reverted_shas(repo, head))
    frozen: dict[str, set[str]] = dict((k, set(v)) for k, v in _load_json(repo / LEGACY_FILE).items())
    tracked = [p for p in git_text(repo, ("ls-files", "--", "specs/*/status.json")).splitlines() if p]
    for path in tracked:
        try:
            old = json.loads(git_text(repo, ("show", f"{head}:{path}")) or "{}")
        except json.JSONDecodeError:
            continue
        for rid, shas in canonical_lists(
            legacy_landings(old if isinstance(old, dict) else {}, resolve), aliases
        ).items():
            extra = {sha[:12] for sha in shas if sha not in landed_by.get(rid, set())}
            if rid and extra:
                frozen.setdefault(rid, set()).update(extra)
    target = repo / LEGACY_FILE
    if frozen:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render({k: sorted(v) for k, v in sorted(frozen.items())}), encoding="utf-8")
    return sum(len(v) for v in frozen.values())


def generate_at(source: str, commit: str, reference: str | None = None) -> dict[str, dict]:
    """Status documents of ``source`` (a local repository path or clone URL) at ``commit``.

    Readers that see a repository only as a commit (the architecture explorer, the
    story chart) compute status from a throwaway clone: blobless for a URL, object-
    sharing for a local path; the source repository is never written.
    A ``reference`` repository on this machine lends its objects to the clone, so only what it lacks is fetched.
    Keys are repository-relative ``specs/<dir>/status.json`` paths.
    """
    import subprocess
    import tempfile

    from pipelines_hooks.core.gitenv import sanitized_env

    # A stalled transfer fails after 30 s instead of holding the build for the command timeout; the caller retries.
    env = {**sanitized_env(), "GIT_HTTP_LOW_SPEED_LIMIT": "1000", "GIT_HTTP_LOW_SPEED_TIME": "30"}
    with tempfile.TemporaryDirectory(prefix="spec-status-") as tmp:
        local = Path(source).is_dir()
        clone = [
            "git",
            "clone",
            "-q",
            "--no-checkout",
            *(["--shared"] if local else ["--filter=blob:none"]),
            *(["--reference-if-able", reference] if reference and not local else []),
            source,
            tmp,
        ]
        subprocess.run(clone, env=env, check=True, capture_output=True, timeout=75)
        if not local:  # later lazy blob fetches run without the process environment, so the clone carries the limit
            for key, value in (("http.lowSpeedLimit", "1000"), ("http.lowSpeedTime", "30")):
                subprocess.run(["git", "-C", tmp, "config", key, value], env=env, check=True, capture_output=True)
        if local:  # keep the source's own identity (its origin), not the local path
            origin = subprocess.run(
                ["git", "-C", source, "remote", "get-url", "origin"], env=env, capture_output=True, text=True
            ).stdout.strip()
            if origin:
                subprocess.run(["git", "-C", tmp, "remote", "set-url", "origin", origin], env=env, check=True)
            else:
                subprocess.run(["git", "-C", tmp, "remote", "remove", "origin"], env=env, check=True)
        subprocess.run(
            ["git", "-C", tmp, "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", commit],
            env=env,
            check=True,
            capture_output=True,
            timeout=600 if local else 75,  # a hung transfer is cut and the caller retries on a fresh clone
        )
        root = Path(tmp)
        importers = checkouts((repository_owner(root) or root.name).rsplit("/", 1)[-1], fetch=True)
        return {str(path.relative_to(root)): doc for path, doc in generate(root, "HEAD", importers).items()}
