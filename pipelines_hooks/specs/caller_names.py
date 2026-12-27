"""Names that are called without being written: composed handler names and exports of a library."""

from __future__ import annotations

import re
from functools import cached_property
from pathlib import PurePosixPath
from typing import NamedTuple

#: Where a constant part of a name is joined to something else and the result names a function.
_COMPOSED = (
    re.compile(r"\{__name__\}\.(?P<head>[A-Za-z_]\w*_)(?=[\"'{])"),
    re.compile(r"__name__ *\+ *[\"']\.(?P<head>[A-Za-z_]\w*_)[\"']"),
    re.compile(r"\bhandler *= *f[\"'][\w.]*?\.(?P<head>[A-Za-z_]\w*_)\{"),
    re.compile(r"[\"'](?P<head>(?:handle|cmd|do|visit)_\w*)[\"'] *\+"),
    re.compile(r"f[\"'](?P<head>(?:handle|cmd|do|visit)_)\{"),
)
_LOOKED_UP = (
    re.compile(r"getattr\([^()\n]*?, *f?[\"'](?P<head>[A-Za-z_]\w{2,}_)(?:\{|[\"'] *\+)"),
    re.compile(r"getattr\([^()\n]*?, *f[\"']\{[^}\n]*\}(?P<tail>_\w{3,})[\"']"),
)
#: Every composing form writes one of these.
_MARKS = ("getattr(", "__name__", "handler", "handle_", "cmd_", "do_", "visit_")
_LITERAL_ID = re.compile(r"[\"']([a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+)[\"']")
#: One table entry that writes its operation id and the constant rest of its handler name.
_PAIR = re.compile(
    r"op_id *= *[\"'](?P<id>[\w.]+)[\"'](?:(?!op_id).){0,800}?handler *= *(?P<var>\w+) *\+ *[\"'](?P<rest>\w+)[\"']",
    re.S,
)
#: The whole handler name is composed from the operation id in hand.
_FROM_ID = re.compile(r"(?:\.|[\"'])(?P<head>handle_)(?:\{[^}\n]*\bop_id\b|[\"'] *\+ *op_id\b)")
_PY_ALL = re.compile(r"^__all__[^=\n]*=[ \t]*[\[(](?P<names>[^\])]*)[\])]", re.M)
_PY_REEXPORT = re.compile(r"^from[ \t]+[.\w]+[ \t]+import[ \t]+(?P<names>\([^)]*\)|[^\n]*)", re.M)
_TS_REEXPORT = re.compile(
    r"^export[ \t]+(?:type[ \t]+)?(?:\*|\{(?P<names>[^}]*)\})[ \t]*from[ \t]+[\"'](?P<from>[^\"']+)", re.M
)
_CLASS = re.compile(r"\s*(?:export[ \t]+)?(?:default[ \t]+)?class[ \t]+\w+")
_NEXT_TOP = re.compile(r"^[^ \t\n#)\]}]", re.M)
_METHOD = re.compile(r"^(?:    |  )(?:(?:public |static )*(?:async[ \t]+)?(?:def[ \t]+)?)([a-zA-Z]\w*)[ \t]*\(", re.M)
_WORD = re.compile(r"[A-Za-z_]\w*")


def _written_as_id(text: str, op_id: str) -> bool:
    """True when ``text`` declares ``op_id`` itself, not only mentions it."""
    return bool(re.search(rf"op_id *= *[\"']{re.escape(op_id)}[\"']", text))


class _Composed(NamedTuple):
    head: str
    tail: str
    path: str
    #: Looked up on an object, which may be of a class in any file.
    anywhere: bool


class Names:
    """The composed names and the exports of one tree."""

    def __init__(self, sources: dict[str, str], definitions: dict[str, list[tuple[str, int]]]) -> None:
        self.sources, self.definitions = sources, definitions

    @cached_property
    def composed(self) -> list[_Composed]:
        found = []
        for path, text in self.sources.items():
            if not ("_" in text and any(mark in text for mark in _MARKS)):
                continue
            for patterns, anywhere in ((_COMPOSED, False), (_LOOKED_UP, True)):
                for pattern in patterns:
                    for match in pattern.finditer(text):
                        groups = match.groupdict()
                        found.append(_Composed(groups.get("head") or "", groups.get("tail") or "", path, anywhere))
        return list(dict.fromkeys(found))

    def fits(self, name: str, files: list[str]) -> str:
        """``"listed"`` when an operation id of the composing table names it, ``"fits"`` when it only could."""
        answer = ""
        for part in self.composed:
            if not (name.startswith(part.head) and name.endswith(part.tail) and len(name) > len(part.head + part.tail)):
                continue
            home = PurePosixPath(part.path).parent
            if not part.anywhere and not any(PurePosixPath(f).parent == home for f in files):
                continue
            rest = name[len(part.head) : len(name) - len(part.tail)]
            ids = (i.replace(".", "_") for i in _LITERAL_ID.findall(self.sources[part.path]))
            if any(i == rest or i.endswith("_" + rest) for i in ids):
                return "listed"
            answer = "fits"
        return answer

    @cached_property
    def _tables(self) -> list[tuple[str, str]]:
        """The files that compose handler names: only they can be an operation table."""
        heads = {p.path for p in self.composed if p.head}
        return [(path, text) for path, text in self.sources.items() if path in heads or _FROM_ID.search(text)]

    def operation(self, op_id: str) -> tuple[str, list[str]] | None:
        """The handler a table composes for ``op_id``: its name and files, no files when no function has it."""
        for path, text in self._tables:
            if f'"{op_id}"' not in text and f"'{op_id}'" not in text:
                continue
            heads = [p.head for p in self.composed if p.path == path and p.head]
            for pair in _PAIR.finditer(text):
                if pair["id"] == op_id and heads:
                    return self._declared([head + pair["rest"] for head in heads])
            composed = _FROM_ID.search(text)
            if composed and (PurePosixPath(path).stem == op_id.split(".")[0] or _written_as_id(text, op_id)):
                parts = op_id.split(".")
                return self._declared([composed["head"] + "_".join(parts[i:]) for i in range(len(parts))])
        return None

    def _declared(self, names: list[str]) -> tuple[str, list[str]]:
        for name in names:
            if name in self.definitions:
                return name, sorted({path for path, _ in self.definitions[name]})
        return names[0], []

    @cached_property
    def exported(self) -> frozenset[str]:
        """Names a published package hands out: ``__all__``, package re-exports and entry re-exports."""
        found: set[str] = set()
        python = any(p == "pyproject.toml" and "[project]" in t for p, t in self.sources.items())
        manifest = self.sources.get("package.json", "")
        script = '"exports"' in manifest and '"private": true' not in manifest
        for path, text in self.sources.items():
            if python and path.endswith(".py"):
                for match in _PY_ALL.finditer(text):
                    found.update(_WORD.findall(match["names"]))
                if PurePosixPath(path).name == "__init__.py":
                    for match in _PY_REEXPORT.finditer(text):
                        found.update(_WORD.findall(match["names"]))
            elif script and PurePosixPath(path).stem == "index":
                for match in _TS_REEXPORT.finditer(text):
                    if match["names"]:
                        found.update(_WORD.findall(match["names"]))
                    else:
                        stem = PurePosixPath(match["from"]).name
                        behind = (p for p in self.sources if PurePosixPath(p).stem == stem)
                        found.update(n for p in behind for n, at in self.definitions.items() if p in dict(at))
        return frozenset(found | self._methods_of(found))

    def _methods_of(self, classes: set[str]) -> set[str]:
        """The public methods of exported classes: a consumer calls them on an object it holds."""
        methods: set[str] = set()
        for name in classes:
            for path, offset in self.definitions.get(name, ()):
                text = self.sources[path]
                declared = _CLASS.match(text, offset) if path.endswith((".py", ".ts", ".tsx")) else None
                if not declared:
                    continue
                end = _NEXT_TOP.search(text, declared.end())
                body = text[declared.end() : end.start() if end else len(text)]
                methods.update(_METHOD.findall(body))
        return methods
