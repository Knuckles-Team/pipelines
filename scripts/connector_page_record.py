#!/usr/bin/env python3
"""Write the page record of one connector from committed sources only (PIPE-PAGES-R100).

The record names the connector by the name it was given (its package name, equal to its repository name),
the system it reaches, its category and the addresses the connector bar links. Sources: the package metadata,
the connector texts file of the front site and the architecture explorer model. No network is read, so the
Pages build is deterministic. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipelines_hooks.connector.pages import RecordError, categories, category_of  # noqa: E402,F401

MODEL = ROOT / "scripts" / "architecture_explorer" / "model.json"
ORG = "Knuckles-Team"
RECORD_FILE = "connector-page.json"


def build_record(repo: str, *, pyproject: dict, entries: dict[str, dict], model: dict) -> dict:
    """The record. ``pyproject`` is the parsed project file, ``entries`` the connector texts keyed by repository."""
    project = pyproject.get("project", {})
    package = project.get("name") or repo
    if package != repo:
        raise RecordError(f"CONNECTOR_NAME_MISMATCH: package name {package!r} differs from repository {repo!r}")
    entry = entries.get(repo, {})
    category = category_of(model, repo)
    return {
        "schema": 1,
        "id": repo,
        "name": package,
        "system": entry.get("system") or entry.get("name") or "",
        "category": category,
        "purpose": entry.get("sentence") or project.get("description", ""),
        "version": project.get("version", ""),
        "hub_url": f"/connectors/{repo}/",
        "category_url": f"/connectors/{category['key']}/",
        "home_url": "/",
        "repo_url": f"https://github.com/{ORG}/{repo}",
    }


def load_entries(path: Path | None) -> dict[str, dict]:
    if not path or not path.is_file():
        return {}
    return {e["repo"]: e for e in json.loads(path.read_text(encoding="utf-8"))}


def write_record(repo: str, *, pyproject: Path, copy: Path | None, model: Path, out: Path) -> dict:
    record = build_record(
        repo,
        pyproject=tomllib.loads(pyproject.read_text(encoding="utf-8")) if pyproject.is_file() else {},
        entries=load_entries(copy),
        model=json.loads(model.read_text(encoding="utf-8")),
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--pyproject", type=Path, default=Path("pyproject.toml"))
    parser.add_argument("--copy", type=Path, help="the front site's connector texts file")
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--out", type=Path, required=True, help="where connector-page.json is written")
    args = parser.parse_args(argv)
    try:
        record = write_record(args.repo, pyproject=args.pyproject, copy=args.copy, model=args.model, out=args.out)
    except RecordError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(f"connector page record: {record['name']} in {record['category']['key']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
