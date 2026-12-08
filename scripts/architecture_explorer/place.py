"""Place every spec row on the deepest architecture node it belongs to.

Order of evidence: the ``Part:`` declaration of the row's family (PIPE-PAGES-R063), the
transitional ``fam`` claims of the model (until the R063.5 migration wave cuts them over),
explicit ID rules (any part of the row's repository), title keywords, cited code paths
(longest prefix), the placement of the parent row, requirement-text keywords, title
keywords across the whole repository (a row filed under a sibling family still names its
part), then the parent row's part wherever it sits. A family whose spec declares no part,
or names one outside its repository, places on its repository's top-level part and joins
that part's ``unplaced`` list with the gate code of PIPE-PAGES-R063.2; the build never
refuses for placement. External nodes (people, outside clients) never take rows.
"""

from __future__ import annotations

import re
from collections import defaultdict

from pipelines_hooks.specs.family_scope import family_claims
from pipelines_hooks.specs.part_line import PART_RE

PATH_RE = re.compile(
    r"((?:crates|src|arbora|scion_sdk|agent_utilities|agent_terminal_ui|tests|scripts|native|"
    r"epistemic_graph|contract|clients|docker|packaging|\.github)/[A-Za-z0-9_./\-]+)"
)


class Tree:
    """Index over the architecture model."""

    def __init__(self, root: dict) -> None:
        self.root = root
        self.nodes: dict[str, dict] = {}
        self.parent: dict[str, str | None] = {}
        self.order: list[str] = []
        self._walk(root, None, 0, None, "core")
        self.pre = {nid: i for i, nid in enumerate(self.order)}

    def _walk(self, node: dict, parent: str | None, depth: int, repo: str | None, layer: str) -> None:
        node.setdefault("children", [])
        node["repo"] = node.get("repo") or repo
        node["layer"] = node.get("layer") or layer
        node["level"] = depth
        self.nodes[node["id"]] = node
        self.parent[node["id"]] = parent
        self.order.append(node["id"])
        node["_kw"] = re.compile(node["kw"], re.I) if node.get("kw") else None
        node["_ids"] = [re.compile(i if "(" in i else re.escape(i) + r"$") for i in node.get("ids", [])]
        for child in node["children"]:
            self._walk(child, node["id"], depth + 1, node["repo"], node["layer"])

    def add_child(self, parent_id: str, child: dict) -> None:
        parent = self.nodes[parent_id]
        parent["children"].append(child)
        self._walk(child, parent_id, parent["level"] + 1, parent["repo"], parent["layer"])
        self.pre = {nid: i for i, nid in enumerate(self.order)}

    def subtree(self, nid: str) -> set[str]:
        out, stack = set(), [nid]
        while stack:
            cur = stack.pop()
            out.add(cur)
            stack.extend(c["id"] for c in self.nodes[cur]["children"])
        return out


def validate_code(tree: Tree, files: dict[str, set[str]]) -> list[tuple[str, str]]:
    """Drop code paths that do not exist on the scanned commit; return what was dropped."""
    dropped = []
    for node in tree.nodes.values():
        repo_files = files.get(node["repo"] or "", set())
        keep = []
        for path in node.get("code", []):
            prefix = path.rstrip("/") + "/"
            if path in repo_files or any(f.startswith(prefix) for f in repo_files):
                keep.append(path)
            else:
                dropped.append((node["id"], path))
        node["code"] = keep
    return dropped


def _group_key(kind: str, title: str) -> str | None:
    if kind == "cqconn":
        match = re.match(r"^([a-z0-9][a-z0-9\-]*) competency rollup", title)
        if match:
            return match.group(1)
        return (
            "Vocabulary additions" if re.search(r"additions(?:\s+plus\b.*)?\s+rollup|vocabulary", title, re.I) else None
        )
    match = re.search(r"`([a-z0-9][a-z0-9\-]+)`", title)
    return match.group(1) if match else None


def add_dynamic_groups(tree: Tree, rows: list[dict]) -> None:
    """Create one child per connector rollup for families declared with ``dyn``."""
    by_id = {r["id"]: r for r in rows}
    for nid in list(tree.order):
        node = tree.nodes[nid]
        if not node.get("dyn"):
            continue
        groups: dict[str, set[str]] = defaultdict(set)
        for row in rows:
            if row["repo"] == node["repo"] and row.get("family_key", row["family"]) in node.get("fam", []):
                root_id = row["id"].split(".")[0]
                key = _group_key(node["dyn"], by_id.get(root_id, {}).get("title", ""))
                if key:
                    groups[key].add(root_id)
        for key in sorted(groups):
            slug = re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")
            child = {
                "id": f"{nid}.{slug}",
                "label": key,
                "role": f"{len(groups[key])} rollup(s)",
                "desc": f"The {key} rows for this part. Acceptance tests prove each answer.",
                "ids": [re.escape(x) + r"(\.|$)" for x in sorted(groups[key])],
            }
            tree.add_child(nid, child)


def add_declared_parts(tree: Tree, rows: list[dict]) -> None:
    """Create each repository's child parts from the union of its specs' ``Part:`` ids.

    One node per dotted prefix under the repository's top-level part, labelled by the declared
    label or else by the last segment in title case. A prefix that already has a node keeps it.
    A declaration whose first segment is not the repository's own top-level part id creates
    nothing here; the spec-standard gate reports it as ``PART_OUTSIDE_REPO``.
    """
    tops: dict[str, list[str]] = defaultdict(list)
    for nid in tree.order:
        node = tree.nodes[nid]
        if node["repo"] and not node.get("external") and node["level"] == 1:
            tops[node["repo"]].append(nid)
    by_repo: dict[str, dict[str, str]] = {}
    for row in sorted(rows, key=lambda r: r["id"]):
        part = row.get("part") or ""
        if part and PART_RE.match(part):
            by_repo.setdefault(row["repo"], {}).setdefault(part, row.get("part_label") or "")
    for repo, declarations in sorted(by_repo.items()):
        for part, label in sorted(declarations.items()):
            first = part.split(".")[0]
            top = next((nid for nid in tops.get(repo, []) if tree.nodes[nid]["id"] == first), None)
            if top is None:
                # The first segment is not a top-level part of this repository; the gate reports it.
                continue
            parent = top
            segments = part.split(".")
            for depth, segment in enumerate(segments[1:], 1):
                child_id = f"{parent}.{segment}"
                if child_id in tree.nodes:
                    parent = child_id
                    continue
                last = depth == len(segments) - 1
                name = label if last and label else segment.replace("-", " ").title()
                tree.add_child(
                    parent,
                    {
                        "id": child_id,
                        "label": name,
                        "role": "declared spec part",
                        "desc": f"The {name} part of {tree.nodes[top]['label']}, declared by its specs' Part: lines.",
                    },
                )
                parent = child_id


class Placer:
    """Assign each row to one node."""

    def __init__(self, tree: Tree) -> None:
        self.tree = tree
        self.home: dict[tuple[str, str], str] = {}
        self.repo_nodes: dict[str, list[str]] = defaultdict(list)
        self.repo_top: dict[str, str] = {}
        for nid in tree.order:
            node = tree.nodes[nid]
            if node.get("external"):
                continue
            if node["repo"]:
                self.repo_nodes[node["repo"]].append(nid)
                if node["level"] == 1:
                    self.repo_top.setdefault(node["repo"], nid)
        # Transitional until the R063.5 migration wave: the model's fam claims stay until every
        # scanned repository declares its parts; a declared Part: line always wins over a claim.
        for repo, fam, nid in family_claims(tree.root):
            self.home[(repo, fam)] = nid
        self.external = {nid for nid in tree.order if tree.nodes[nid].get("external")}
        self.sub = {nid: tree.subtree(nid) - self.external for nid in tree.nodes}
        self.placed: dict[str, str] = {}
        self.how: dict[str, str] = {}
        self.unplaced: dict[str, list[dict]] = defaultdict(list)

    def _best(self, cands) -> str | None:
        nodes = self.tree.nodes
        ranked = sorted(cands, key=lambda x: (-nodes[x]["level"], not nodes[x].get("glob"), self.tree.pre[x]))
        return ranked[0] if ranked else None

    def _home(self, row: dict) -> str | None:
        part = row.get("part") or ""
        if part:
            node = self.tree.nodes.get(part)
            if node and not node.get("external") and node["repo"] == row["repo"]:
                return part
            # A declaration that is not this repository's own part places nowhere: the row goes to
            # the repository's top-level part and joins the Unplaced list with its gate code (R063.4).
            return None
        # Transitional until the R063.5 migration wave cuts the claims over: the model's fam claims
        # place a family whose spec declares no part; a declared part never falls back to a claim.
        return self.home.get((row["repo"], row.get("family_key", row["family"]))) or self.home.get((row["repo"], "*"))

    @staticmethod
    def unplaced_code(row: dict) -> str:
        """The PIPE-PAGES-R063.2 gate code of the row's family declaration."""
        part = row.get("part") or ""
        if not part:
            return "PART_MISSING"
        if not PART_RE.match(part):
            return "PART_MALFORMED"
        return "PART_OUTSIDE_REPO"

    def _code_match(self, row: dict, home: str) -> str | None:
        nodes = self.tree.nodes
        paths = {p.rstrip(".,;:)`'").split("::")[0] for p in PATH_RE.findall(row["text"])}
        best = None
        for nid in self.repo_nodes[row["repo"]]:
            if nid not in self.sub[home] and nodes[nid]["level"] < nodes[home]["level"]:
                continue
            for code in nodes[nid].get("code", []):
                if any(t == code or t.startswith(code.rstrip("/") + "/") for t in paths):
                    key = (len(code), nodes[nid]["level"], -self.tree.pre[nid], nid)
                    best = max(best, key) if best else key
        return best[3] if best and best[3] != home else None

    def _parent_match(self, row: dict, allowed: set[str] | None) -> str | None:
        """The parent row's part: inside ``allowed``, or anywhere when the parent left its family
        by repository-wide evidence (``allowed`` None means any part of the repository)."""
        pid = row["id"].rsplit(".", 1)[0] if "." in row["id"] else None
        while pid and pid not in self.placed:
            pid = pid.rsplit(".", 1)[0] if "." in pid else None
        if not pid or self.how.get(pid) == "fallback":
            return None
        if allowed is None or self.placed[pid] in allowed or self.how[pid] in ("id", "repo"):
            return self.placed[pid]
        return None

    def _repo_title(self, row: dict, home: str) -> str | None:
        """Title keywords of any part of the same repository outside the home subtree.

        Only for a home with children: a row on a leaf home is already placed.
        The longest keyword match wins, then the deepest part.
        """
        nodes = self.tree.nodes
        if len(self.sub[home]) == 1:
            return None
        hits = []
        for x in self.repo_nodes[row["repo"]]:
            match = nodes[x]["_kw"].search(row["title"]) if nodes[x]["_kw"] and x not in self.sub[home] else None
            if match and x not in self.external:
                hits.append((-len(match.group(0)), -nodes[x]["level"], self.tree.pre[x], x))
        return min(hits)[3] if hits else None

    def place(self, row: dict) -> tuple[str | None, str]:
        nodes = self.tree.nodes
        home = self._home(row)
        if home is None:
            # No declaration and no transitional claim: the repository's top-level part carries the
            # row and lists it under Unplaced; the build never refuses for placement (R063.4).
            return self.repo_top.get(row["repo"]) or "root", "unplaced"
        repo = set(self.repo_nodes[row["repo"]]) - self.external
        glob = {x for x in self.repo_nodes[row["repo"]] if nodes[x].get("glob") and x not in self.sub[home]}
        scope = [x for x in self.sub[home] if x != home]
        steps = (
            (
                "id",
                lambda: self._best([x for x in repo if any(p.match(row["id"]) for p in nodes[x]["_ids"])]),
            ),
            (
                "title",
                lambda: self._best(
                    [x for x in [*scope, *glob] if nodes[x]["_kw"] and nodes[x]["_kw"].search(row["title"])]
                ),
            ),
            ("code", lambda: self._code_match(row, home)),
            ("parent", lambda: self._parent_match(row, self.sub[home] | glob)),
            ("body", lambda: self._best([x for x in scope if nodes[x]["_kw"] and nodes[x]["_kw"].search(row["req"])])),
            ("repo", lambda: self._repo_title(row, home)),
            ("parent", lambda: self._parent_match(row, None) if len(self.sub[home]) > 1 else None),
        )
        for how, step in steps:
            found = step()
            if found:
                return self._descend(row, found), how
        return home, "fallback"

    def _descend(self, row: dict, nid: str) -> str:
        """Refine a placement on a part with children down to the deepest child the row names.

        Evidence inside the part's subtree, in order: title keywords, the parent row's part,
        requirement-text keywords. A part with children is a container, never a leftover bucket.
        """
        nodes = self.tree.nodes
        while nodes[nid]["children"]:
            inner = self.sub[nid] - {nid}
            pid = row["id"].rsplit(".", 1)[0] if "." in row["id"] else None
            while pid and pid not in self.placed:
                pid = pid.rsplit(".", 1)[0] if "." in pid else None
            found = (
                self._best([x for x in inner if nodes[x]["_kw"] and nodes[x]["_kw"].search(row["title"])])
                or (self.placed[pid] if pid and self.placed[pid] in inner else None)
                or self._best([x for x in inner if nodes[x]["_kw"] and nodes[x]["_kw"].search(row["req"])])
            )
            if not found:
                # Stuck on a container: the parent row's part, when it is a part of the same repository.
                if pid and self.placed[pid] in self.repo_nodes[row["repo"]] and self.placed[pid] != nid:
                    return self._descend({**row, "id": pid}, self.placed[pid])
                break
            nid = found
        return nid

    def run(self, rows: list[dict]) -> dict[str, list[dict]]:
        direct: dict[str, list[dict]] = defaultdict(list)
        for row in sorted(rows, key=lambda r: r["id"].count(".")):
            nid, how = self.place(row)
            self.placed[row["id"]], self.how[row["id"]] = nid, how
            direct[nid].append(row)
            if how == "unplaced":
                self.unplaced[nid].append(
                    {"id": row["id"], "family": row.get("family_key", row["family"]), "code": self.unplaced_code(row)}
                )
        return direct


def unmapped_violations(tree: Tree, direct: dict[str, list[dict]], allow: list[str]) -> list[str]:
    """Every row on the Unmapped part (its family has no node) or on an external part that the
    reviewed allowlist (``repo:ID`` entries) does not name. A row that matches no child keyword
    sits on its family's own node and is not a violation.

    A row on an external part is always a violation: external parts take no rows.
    """
    allowed = set(allow)
    out = []
    for nid, rows in direct.items():
        node = tree.nodes[nid]
        for row in rows:
            key = f"{row['repo']}:{row['id']}"
            leftover = bool(node.get("unmapped"))
            if node.get("external") or (leftover and key not in allowed):
                out.append(key)
    return sorted(out)
