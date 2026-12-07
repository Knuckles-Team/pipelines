"""One canonicalization step: retired spec prefixes become their canonical form before placement.

A repository that renames its spec prefix lists the retired prefix in ``.config/spec-aliases.toml``
(reference/spec-standard.md). Rows and ``model.json`` keys both go through ``canonical_id`` here, so a
rename never unmaps rows and the model may use either the retired or the current key.
"""

from __future__ import annotations

from pipelines_hooks.specs.aliases import canonical_id
from pipelines_hooks.specs.family_scope import canonical_family, prefix_aliases


def tag_family_keys(snaps) -> None:
    """Give each row ``family_key``: its spec directory name with the repository's retired prefix replaced."""
    for snap in snaps:
        for row in snap.rows:
            row["family_key"] = canonical_family(row["family"], snap.aliases)


def merged_aliases(snaps) -> dict[str, str]:
    """Every scanned repository's retired prefix -> canonical prefix."""
    return {k: v for snap in snaps for k, v in prefix_aliases(snap.aliases).items()}


def canonical_model(node: dict, aliases: dict[str, str]) -> None:
    """Rewrite ``fam`` and ``ids`` keys of the model tree (in place) to canonical prefixes."""
    for key in ("fam", "ids"):
        if key in node:
            node[key] = [canonical_id(v, aliases) for v in node[key]]
    for child in node.get("children", []):
        canonical_model(child, aliases)


def failure_message(errors: dict[str, str], limit: int = 20) -> str:
    """The cause of a refused build: the snapshot errors per repository.

    The build refuses only on snapshot errors (PIPE-PAGES-R063.4): a family that places nowhere
    is listed under the ``Unplaced`` heading of its repository's part, never a refusal.
    """
    lines = ["source-chart build refused."]
    if errors:
        lines.append(f"snapshot errors ({len(errors)} repositories):")
        lines += [f"  {repo}: {err}" for repo, err in sorted(errors.items())[:limit]]
        if len(errors) > limit:
            lines.append(f"  ... and {len(errors) - limit} more")
    return "\n".join(lines)
