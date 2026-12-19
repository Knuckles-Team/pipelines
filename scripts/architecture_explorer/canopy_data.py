"""Canopy data documents: one account of the numbers, the program funnel, the constitution and the metrics.

Pure functions over what the build already holds (snapshots, rows, cards, release view). Each document is
written beside the rows export by ``export.write_documents`` and read by the front site, so every page prints
one number from one source (PIPE-PAGES-R115, R102, R103, R111). A metric has a value only when a record backs
it; with no record it reads ``not measured`` and names the source that would supply it (PIPE-PAGES-R118).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

SCHEMA_VERSION = 1
STATES = ("VERIFIED", "LANDED", "SPECIFIED", "RETIRED")
ARTICLE_RE = re.compile(r"^###\s+([IVXL]+)\.\s+(.+?)\s*$", re.M)
GATE_RE = re.compile(r"^- `([a-z0-9][a-z0-9-]*)`", re.M)
INHERITS_RE = re.compile(r"organization constitution[^\n]{0,160}?\b(?:v|version)\s*([0-9]+(?:\.[0-9]+){1,2})", re.I)
VERSION_RE = re.compile(r"\*\*Version\*\*:\s*([0-9]+(?:\.[0-9]+){1,2})|Version\W{0,4}:?\W{0,4}([0-9]+\.[0-9]+\.[0-9]+)")
FIRST_SENTENCE = re.compile(r"(.+?[.!?])(?:\s|$)", re.S)
DEFINITIONS = {
    "verified": "A row whose implementing commit is on the default branch and whose bound tests exist.",
    "landed": "A row whose implementing commit is on the default branch and whose tests are not yet bound.",
    "specified": "A row that is written and not yet landed. It is open work.",
    "retired": "A row that was closed and leaves the percentage.",
    "delivered": "A verified row whose release scenario passed. It is not measured until a scenario run reports it.",
    "connector": "A connector repository that is in the directory: registered, not archived and not a core project.",
    "discovered": "A repository of the organization with specs that the directory does not list yet.",
}


def registered_connectors(scanned: list[dict], core) -> list[str]:
    """The connectors of the directory: connector repositories that are registered, live and not core projects."""
    return sorted(
        e["name"] for e in scanned if e.get("kind") == "connector" and not e.get("discovered") and e["name"] not in core
    )


def core_slugs(shell_path: Path) -> frozenset[str]:
    """The slugs of the core projects named by the shared shell data."""
    return frozenset(p["slug"] for p in json.loads(shell_path.read_text(encoding="utf-8"))["projects"])


def _pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def state_counts(rows: list[dict]) -> dict[str, int]:
    count = Counter(r["status"] for r in rows)
    return {s: count.get(s, 0) for s in STATES}


def numbers(snaps: list, rows: list[dict], scanned: list[dict], core: set[str], built_at: str, rel: dict) -> dict:
    """The one account: repositories scanned, connectors by one definition, rows by state, and the delivered share."""
    kind = {e["name"]: e for e in scanned}
    discovered = sorted(e["name"] for e in scanned if e.get("discovered"))
    registered = registered_connectors(scanned, core)
    total = state_counts(rows)
    active = sum(v for k, v in total.items() if k != "RETIRED")
    by_repo: dict[str, dict] = {}
    for snap in snaps:
        mine = [r for r in rows if r["repo"] == snap.repo]
        if mine:
            entry = state_counts(mine)
            entry["kind"] = kind.get(snap.repo, {}).get("kind", "")
            entry["families"] = len({r["family"] for r in mine})
            by_repo[snap.repo] = entry
    scenarios = [r for r in rel.get("releases", [])]
    passed = [r for r in scenarios if r.get("scenario_state") == "passed"]
    return {
        "schema_version": SCHEMA_VERSION,
        "built_at": built_at,
        "repositories": {
            "scanned": len(snaps),
            "with_rows": len(by_repo),
            "core": sum(1 for s in snaps if s.repo in core),
            "connectors": len(registered),
            "discovered": len(discovered),
        },
        "connector_repos": registered,
        "discovered_repos": discovered,
        "rows": {"total": len(rows), "active": active, **total},
        "families": len({(r["repo"], r["family"]) for r in rows}),
        "verified_share": _pct(total["VERIFIED"] + total["LANDED"], active),
        "delivered": {
            "value": None if not passed else sum(r.get("verified", 0) for r in passed),
            "status": "not measured" if not passed else "measured",
            "source": "release manifests and scenario runs",
            "scenarios_passed": len(passed),
            "scenarios": len(scenarios),
        },
        "by_repo": dict(sorted(by_repo.items())),
        "definitions": DEFINITIONS,
    }


def program(snaps: list, rows: list[dict], cards: dict) -> dict:
    """Rows, tasks, bound tests, landed and verified for every spec family; task drift is stated, not hidden."""
    out: dict[str, dict] = {}
    for snap in snaps:
        fams: dict[str, list[dict]] = {}
        for r in rows:
            if r["repo"] == snap.repo:
                fams.setdefault(r["family"], []).append(r)
        entry = {}
        for family, frows in sorted(fams.items()):
            card = cards.get(snap.repo, {}).get(family, {})
            count = state_counts(frows)
            done, open_ = (card.get("k") or [0, 0])[:2]
            active = len(frows) - count["RETIRED"]
            proven = count["VERIFIED"] + count["LANDED"]
            row_share = _pct(proven, active)
            task_share = _pct(done, done + open_)
            entry[family] = {
                "title": card.get("t", family),
                "phase": card.get("p", ""),
                "rows": len(frows),
                **{k.lower(): v for k, v in count.items()},
                "tests_bound": sum(1 for r in frows if r.get("verified_by")),
                "tasks_done": done,
                "tasks_open": open_,
                "documents": sorted(
                    k for k in ("spec", "plan", "tasks", "test-spec", "research") if _has(snap, family, k)
                ),
                "task_drift": bool(row_share is not None and task_share is not None and row_share - task_share >= 25),
            }
        if entry:
            out[snap.repo] = entry
    return {"schema_version": SCHEMA_VERSION, "families": out}


def _has(snap, family: str, kind: str) -> bool:
    return f"specs/{family}/{'test-spec' if kind == 'test-spec' else kind}.md" in snap.files


def _version_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(p) for p in re.findall(r"\d+", text)[:3])


def parse_articles(text: str) -> list[dict]:
    """Each article of the organization constitution: number, title, rule sentence, enforcing gates."""
    marks = list(ARTICLE_RE.finditer(text))
    out = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        body = text[m.end() : end]
        rule = next(
            (p.strip() for p in body.split("\n\n") if p.strip() and not p.lstrip().startswith(("*", "<", "-", "#"))), ""
        )
        sentence = FIRST_SENTENCE.match(re.sub(r"\s+", " ", rule))
        block = re.search(r"constitution hooks:.*?-->(.*?)<!-- generated:end", body, re.S)
        gates = GATE_RE.findall(block.group(1)) if block else []
        out.append(
            {
                "number": m.group(1),
                "title": m.group(2),
                "rule": sentence.group(1) if sentence else rule[:200],
                "gates": gates,
            }
        )
    return out


def constitution_doc(snaps: list, org_repo: str = "pipelines") -> dict:
    """The article index of the organization constitution and each repository's inherited version against the current one."""
    org = next((s for s in snaps if s.repo == org_repo and s.constitution), None)
    org_text = org.constitution if org else ""
    vm = VERSION_RE.search(org_text)
    current = (vm.group(1) or vm.group(2)) if vm else ""
    repos = []
    for snap in snaps:
        if not snap.constitution or snap.repo == org_repo:
            continue
        inherits = INHERITS_RE.search(snap.constitution)
        own = VERSION_RE.search(snap.constitution)
        inherited = inherits.group(1) if inherits else ""
        behind = bool(inherited and current and _version_tuple(inherited) < _version_tuple(current))
        repos.append(
            {
                "repo": snap.repo,
                "version": (own.group(1) or own.group(2)) if own else "",
                "inherits": inherited,
                "status": "unreadable" if not inherited else ("behind" if behind else "current"),
            }
        )
    repos.sort(key=lambda r: (r["status"] != "behind", r["repo"]))
    return {
        "schema_version": SCHEMA_VERSION,
        "version": current,
        "articles": parse_articles(org_text),
        "repositories": repos,
        "counts": dict(Counter(r["status"] for r in repos)),
    }


def _records(directory: Path | None, name: str):
    if directory is None:
        return None
    path = directory / f"{name}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _tile(mid: str, label: str, source: str, value=None, unit: str = "", as_of: str = "", detail: str = "") -> dict:
    measured = value is not None
    return {
        "id": mid,
        "label": label,
        "value": value,
        "unit": unit,
        "as_of": as_of if measured else "",
        "source": source,
        "status": "measured" if measured else "not measured",
        "detail": detail,
    }


def metrics(nums: dict, prog: dict, cons: dict, rel: dict, built_at: str, records: Path | None = None) -> dict:
    """The metrics document. Every tile names its source; a tile with no record has a null value."""
    tiles = []
    rows = nums["rows"]
    tiles.append(
        _tile(
            "verified_share",
            "Rows verified or landed, of active rows",
            "spec-status generator over every scanned repository",
            nums["verified_share"],
            "%",
            built_at,
            f"{rows['VERIFIED'] + rows['LANDED']} of {rows['active']} active rows",
        )
    )
    tiles.append(
        _tile("open_rows", "Open rows (specified)", "spec-status generator", rows["SPECIFIED"], "rows", built_at)
    )
    fams = [f for repo in prog["families"].values() for f in repo.values()]
    covered = sum(1 for f in fams if {"plan", "tasks", "test-spec"} <= set(f["documents"]))
    tiles.append(
        _tile(
            "spec_coverage",
            "Families with plan, tasks and test-spec",
            "files of each spec family",
            _pct(covered, len(fams)),
            "%",
            built_at,
            f"{covered} of {len(fams)} families",
        )
    )
    bound = sum(f["tests_bound"] for f in fams)
    tiles.append(
        _tile(
            "tests_bound",
            "Rows with a bound test",
            "verified_by of each row",
            _pct(bound, sum(f["rows"] - f["retired"] for f in fams)),
            "%",
            built_at,
            f"{bound} rows",
        )
    )
    drift = sum(1 for f in fams if f["task_drift"])
    tiles.append(
        _tile(
            "task_drift",
            "Families whose task checkboxes disagree with row state",
            "tasks.md against computed row state",
            drift,
            "families",
            built_at,
        )
    )
    behind = cons["counts"].get("behind", 0)
    tiles.append(
        _tile(
            "constitution_behind",
            "Repositories on an older organization constitution",
            "each repository's constitution against the organization constitution",
            behind,
            "repositories",
            built_at,
            f"organization version {cons['version'] or 'unknown'}",
        )
    )
    tiles.append(
        _tile(
            "delivered",
            "Rows delivered (verified and scenario passed)",
            "release manifests and scenario runs",
            nums["delivered"]["value"],
            "rows",
            built_at,
            f"{nums['delivered']['scenarios_passed']} of {nums['delivered']['scenarios']} scenarios passed",
        )
    )
    for key, label in (
        ("provenance_coverage", "Provenance coverage of claims"),
        ("conflict_rate", "Concurrent-write conflict rate"),
        ("contradictions", "Contradiction records"),
        ("decay_events", "Decay or consolidation events"),
    ):
        got = (rel.get("metrics") or {}).get(key) or {}
        tiles.append(
            _tile(
                key,
                label,
                "latest scenario runs",
                got.get("value"),
                got.get("unit", ""),
                got.get("as_of", ""),
                "" if got else "no scenario run reports it",
            )
        )
    ledger = _records(records, "release-ledger")
    tiles.append(
        _tile(
            "release_cadence",
            "Releases in the last 90 days",
            "release ledger of the repository manager (RM-RELEASE-R040)",
            _cadence(ledger, built_at),
            "releases",
            built_at,
        )
    )
    gate = _records(records, "gate-results")
    tiles.append(
        _tile("gate_pass_rate", "Gate pass rate", "weekly gate aggregate (PIPE-GATES-R130)", _rate(gate), "%", built_at)
    )
    flakes = _records(records, "flake-events")
    tiles.append(
        _tile(
            "flake_events",
            "Flake events in the window",
            "flake event record (PIPE-GATES-R131)",
            None if flakes is None else len(flakes.get("events", [])),
            "events",
            built_at,
        )
    )
    surface = _records(records, "connector-surface")
    tiles.append(
        _tile(
            "connector_surface",
            "Connectors with a complete surface",
            "per-connector surface record (SCION-CONNECTOR-CONTROL-R960)",
            _complete(surface),
            "%",
            built_at,
        )
    )
    cq = _records(records, "competency-runs")
    tiles.append(
        _tile(
            "cq_pass_rate",
            "Competency questions passed in their latest run",
            "competency run records (MEDULLA-CQ-XSRC-R060)",
            _cq(cq),
            "%",
            built_at,
        )
    )
    tiles.append(
        _tile(
            "lead_time",
            "Median days from spec to verified",
            "Git history of each repository (PIPE-PAGES-R119)",
            None,
            "days",
            built_at,
            "planned",
        )
    )
    return {"schema_version": SCHEMA_VERSION, "built_at": built_at, "metrics": tiles}


def _cadence(doc, built_at: str):
    if not doc:
        return None
    from datetime import datetime, timedelta

    now = datetime.fromisoformat(built_at.replace("Z", "+00:00"))
    return sum(
        1
        for r in doc.get("releases", [])
        if datetime.fromisoformat(r["date"].replace("Z", "+00:00")) >= now - timedelta(days=90)
    )


def _rate(doc):
    runs = (doc or {}).get("runs")
    if not runs:
        return None
    return _pct(sum(1 for r in runs if r.get("outcome") == "pass"), len(runs))


def _complete(doc):
    items = (doc or {}).get("connectors")
    if not items:
        return None
    return _pct(sum(1 for c in items if not c.get("missing")), len(items))


def _cq(doc):
    latest = {}
    for run in (doc or {}).get("runs", []):
        latest[run["question"]] = run
    if not latest:
        return None
    return _pct(sum(1 for r in latest.values() if r.get("outcome") == "passed"), len(latest))
