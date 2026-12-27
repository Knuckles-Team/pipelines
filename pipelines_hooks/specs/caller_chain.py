"""Judge the ``Caller chain:`` of a delivered row (PIPE-CONNSPEC-R001.7).

Three verdicts. ``broken``: the tree shows that a step is missing or that nothing
calls it, so the row is not delivered. ``wired``: each named step exists, is used,
and refers to the next one. ``not provable``: the text or the tree does not decide
it; the finding names the step and the row keeps its state. A row without a chain
is not judged.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from pipelines_hooks.specs.caller_index import CODE, Tree, suffix_of

WIRED, BROKEN, UNPROVEN, NO_CHAIN = "wired", "broken", "not provable", "no chain"
#: A name that is gone: it breaks the chain only when no later step of the chain is found.
_GONE = "gone"
_FROM_A_TEST = re.compile(r"\btests?\b|tests/|\bCI\b")

_CHAIN = re.compile(
    r"\bCaller chain:(.*?)(?=(?<=[.\s])(?:Shape|Depends|Trigger|Outcome|Refuses|Lifecycle|Release|Formal|Rule|Code"
    r"|Writes|Refusals?|Consumer|Scope|Test):|\s\|\s|\|\s*$|$)"
)
_SAYS_NONE = re.compile(r"\bno (?:production|served) (?:caller|consumer|entry point)\b|\bnot yet wired\b", re.I)
#: A removal row states that the caller is gone, which is what it delivers.
_ASSERTS_ABSENCE = re.compile(r"\b(?:absent|removed|deleted|retired)\b", re.I)
_SENTENCE = re.compile(r"(?<=\.)\s+(?=[A-Z`])|;\s+")
_ARROW = re.compile(r"\s*(?:->|→)\s*")
_TICKED = re.compile(r"`([^`]+)`(\s*\((?:called at |at )?`?[^()`]*`?\))?")
_PATH = re.compile(
    r"^(?P<path>[\w@.+()\[\]-]*(?:/[\w@.+()\[\]-]*)+|[\w@.+-]+\.(?:rs|py|tsx?|jsx?|mjs|toml|yml|yaml|sh))"
    r"(?:::(?P<name>[\w:.]+))?(?::(?P<line>\d+))?(?::\d+|-\d+|,\s*:?\d+)*$"
)
_NAME = re.compile(r"^(?P<name>[A-Za-z_]\w*(?:(?:::|\.)[A-Za-z_]\w*)*)!?(?:\([^()]*\))?$")
_AT = re.compile(r"\(\s*(?:called at |at )?`?([\w@./+-]+\.\w+)(?::(\d+))?[^()]*\)")
#: Words that put a step, or its caller, outside this repository.
_OUTSIDE = re.compile(
    r"\b(?:connectors?|arbora|medulla|meristem|scion|overstory|tuig|understory|axil|arbora-city|arbora-ide"
    r"|repository-manager|pipelines|downstream|consumers?|hosts?|third[- ]party|external|client application"
    r"|the CI|CI runs)\b|\b(?:ARBORA|MEDULLA|MERISTEM|SCION|OVERSTORY|TUIG|UNDERSTORY|AXIL|CITY|IDE|RM|PIPE|US|CONN)-",
    re.I,
)


#: One code reference, optionally with its file in brackets, and nothing else.
_PLAIN_STEP = re.compile(r"^\s*`[^`]+`\s*(?:\([^()]*\))?[\s.]*$")


class Verdict(NamedTuple):
    state: str
    reason: str = ""


class _Step(NamedTuple):
    text: str
    #: Files each code reference of this step points at; empty when the step names no code of this tree.
    files: list[str]
    name: str
    #: The step names a function or type that this tree calls.
    used: bool


def chain_of(body: str) -> str | None:
    match = _CHAIN.search(body)
    return match.group(1).strip() if match else None


def _is_identifier(name: str) -> bool:
    """A function or type form: ``a_b``, ``CamelCase``, ``a::b`` or ``Type.method``."""
    last = re.split(r"::|\.", name)[-1]
    if last.isupper() or len(last) < 3:
        return False
    return "_" in last or "::" in name or (last[0].isupper() and any(c.islower() for c in last[1:]))


def _language(path: str) -> str:
    return suffix_of(path) if suffix_of(path) in (".py", ".rs") else "script"


class _Judge:
    def __init__(self, tree: Tree, own: str) -> None:
        self.tree, self.own = tree, own.lower()

    def _outside(self, text: str) -> bool:
        if self.own != "pipelines" and "pipelines-hook" in text:
            return True
        plain = re.sub(r"`[^`]*`", " ", text)
        if self.own != "medulla" and re.search(r"\bengine\b", plain, re.I):
            return True
        return any(m.group(0).lower().rstrip("s-") not in self.own for m in _OUTSIDE.finditer(plain))

    def _missing(self, step: str, what: str) -> Verdict:
        if self._outside(step):
            return Verdict(UNPROVEN, f"`{what}` may belong to another repository")
        return Verdict(_GONE, f"`{what}` is not in the tree")

    def _path(self, step: str, written: str) -> list[str] | Verdict:
        found = self.tree.find(written)
        if found:
            return found
        name = written.strip("/").rsplit("/", 1)[-1]
        if name in self.tree.by_name:
            return Verdict(UNPROVEN, f"`{written}` is not there; a file named `{name}` is elsewhere in the tree")
        head = written.strip("/").split("/")[0]
        if "/" not in written or head not in self.tree.directories:
            return Verdict(UNPROVEN, f"`{written}` may be outside this repository")
        return self._missing(step, written)

    def _symbol(self, step: str, name: str, inside: list[str], tested: bool, so_far: str) -> list[str] | Verdict:
        """Files that declare ``name``; broken when it exists nowhere or nothing calls it."""
        parts = re.split(r"::|\.", name)
        last = parts[-1]
        files = self.tree.defining_files(last)
        if not files:
            if last in self.tree.uses or last in self.tree.test_names:
                return []
            if "." in name and name.islower():
                return Verdict(UNPROVEN, f"no file writes the registry name `{name}`")
            if last in self.tree.all_words:
                return Verdict(UNPROVEN, f"only a comment writes `{name}`")
            return self._missing(so_far, name)
        files = [f for f in files if f in inside] or files
        if len(parts) > 1 and parts[0][:1].isupper() and not self.tree.defining_files(parts[0]):
            return []
        if (
            self.tree.only_a_module(last)
            or self.tree.uses.get(last, 0) > 0
            or last in self.tree.entry_names
            or self.tree.framework_called(last)
        ):
            return files
        public = all(f.endswith(".py") for f in files)
        if self._outside(so_far if public else step) or all("/generated/" in f for f in files):
            return Verdict(UNPROVEN, f"the caller of `{name}` is outside this repository")
        if tested and last in self.tree.test_names:
            return Verdict(UNPROVEN, f"the chain starts at a test and only tests call `{name}`")
        return Verdict(BROKEN, f"nothing calls `{name}`")

    def _unloaded(self, step: str, path: str) -> Verdict | None:
        """A script module that no entry point, page or manifest loads."""
        tree = self.tree
        if not path.startswith("src/") or suffix_of(path) not in (".ts", ".tsx") or path not in tree.sources:
            return None
        if not tree.loaded_scripts or path in tree.loaded_scripts or self._outside(step):
            return None
        return Verdict(BROKEN, f"no entry point loads `{path}`")

    def step(self, text: str, tested: bool, so_far: str) -> tuple[_Step, list[Verdict]]:
        problems: list[Verdict] = []
        files: list[str] = []
        names: list[str] = []
        references = [(m.group(1).strip(), m.group(2) or "") for m in _TICKED.finditer(text)]
        references += [(m.group(1), "") for m in _AT.finditer(text)]
        for written, trailer in references:
            at = _AT.search(trailer)
            inside: list[str] = []
            if at:
                inside = self.tree.find(at.group(1))
            path = _PATH.match(written)
            if path and (suffix_of(path["path"]) or path["path"].endswith("/")):
                found = self._path(text, path["path"])
                if isinstance(found, Verdict):
                    problems.append(found)
                    continue
                name = path["name"]
                if name is None and path["line"] and len(found) == 1:
                    name = self.tree.name_at(found[0], int(path["line"]))
                if name is None:
                    files += found
                    continue
                written, inside = name, found
            symbol = _NAME.match(written)
            if not symbol or symbol["name"].endswith("_") or not _is_identifier(symbol["name"]):
                continue
            declared = self._symbol(text, symbol["name"], inside, tested, so_far)
            if isinstance(declared, Verdict):
                problems.append(declared)
            elif declared:
                files += declared
                names.append(symbol["name"])
        code = [f for f in dict.fromkeys(files) if f.endswith(CODE) and f in self.tree.sources]
        for path_name in code if len(code) == 1 else []:
            unloaded = self._unloaded(text, path_name)
            if unloaded:
                problems.append(unloaded)
        return _Step(text, code, names[0] if names else (code[0] if code else ""), bool(names)), problems

    def chain(self, chain: str) -> Verdict:
        if _SAYS_NONE.search(chain):
            if _ASSERTS_ABSENCE.search(chain):
                return Verdict(UNPROVEN, "the chain states that something is gone; no caller can show that")
            return Verdict(BROKEN, "the chain says that no production caller exists")
        unproven: list[str] = []
        judged = links = 0
        used = False
        for part in _SENTENCE.split(chain):
            previous: _Step | None = None
            gone = ""
            texts = _ARROW.split(part)
            for index, text in enumerate(texts):
                so_far = " ".join(texts[: index + 1])
                step, problems = self.step(text, bool(_FROM_A_TEST.search(texts[0])), so_far)
                for problem in problems:
                    if problem.state == BROKEN:
                        return problem
                    if problem.state == UNPROVEN:
                        unproven.append(problem.reason)
                missing = next((p.reason for p in problems if p.state == _GONE), "")
                if missing:
                    gone = missing
                if not step.files:
                    continue
                judged += 1
                used = used or step.used
                if gone and not missing:
                    unproven.append(f"{gone}, but a later step is")
                    gone = ""
                if previous is not None:
                    links += 1
                    link = self._link(previous, step)
                    if link.state == BROKEN:
                        return link
                    if link.state == UNPROVEN:
                        unproven.append(link.reason)
                previous = step
            if gone:
                return Verdict(BROKEN, gone)
        if unproven:
            return Verdict(UNPROVEN, unproven[0])
        if not judged:
            return Verdict(UNPROVEN, "the chain names no code of this repository")
        if not links and not used:
            return Verdict(UNPROVEN, "the chain names one file and no caller of it")
        return Verdict(WIRED)

    def _link(self, caller: _Step, callee: _Step) -> Verdict:
        """Does the caller refer to the next step: directly, through other files, or not at all."""
        last = re.split(r"::|\.|/", callee.name)[-1]
        languages = [{_language(f) for f in step.files} for step in (caller, callee)]
        targets = set(callee.files)
        if targets & set(caller.files) or any(last in self.tree.words.get(f, ()) for f in caller.files):
            return Verdict(WIRED)
        step = f"`{caller.name}` -> `{callee.name}`"
        crossing = not languages[0] & languages[1]
        # A step written as prose may name its caller anywhere, so only a plain reference can break a link.
        prose = not _PLAIN_STEP.match(caller.text)
        if (
            crossing
            or prose
            or self.tree.refers(caller.files, callee.files)
            or self._outside(caller.text + callee.text)
        ):
            return Verdict(UNPROVEN, f"no direct reference shows {step}")
        return Verdict(BROKEN, f"nothing that `{caller.name}` refers to leads to `{callee.name}`")


def judge(tree: Tree, own: str, chain: str) -> Verdict:
    """The verdict on one caller chain; ``own`` is the name of the repository being judged."""
    if not chain:
        return Verdict(NO_CHAIN)
    return _Judge(tree, own).chain(chain)


def hold_back(tree: Tree, own: str, chains: dict[str, str], records: dict[str, dict[str, object]]) -> None:
    """Judge each delivered record and send one with a broken chain back to SPECIFIED, naming the step."""
    for rid, record in records.items():
        if record["delivery_state"] not in ("LANDED", "VERIFIED"):
            continue
        verdict = judge(tree, own, chains[rid])
        if verdict.state == NO_CHAIN:
            continue  # today's rule, and the record stays as it is
        record["caller_chain"] = verdict.state
        if verdict.reason:
            record["caller_chain_finding"] = verdict.reason
        if verdict.state == BROKEN:
            record["delivery_state"] = "SPECIFIED"
