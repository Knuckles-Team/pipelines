"""What the tracked tree of a repository defines and refers to, read once for the caller-chain check.

Text only, one pass, no build: definitions are found by the declaration forms of
Python, Rust and TypeScript, and a reference is a name written outside a comment,
an import or a re-export. Tests, specs and notes are not callers.
"""

from __future__ import annotations

import bisect
import posixpath
import re
import sys
from collections import defaultdict
from functools import cached_property
from pathlib import Path, PurePosixPath

from pipelines_hooks.core.gitenv import git_text
from pipelines_hooks.specs.caller_names import Names

_SCRIPTED = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
CODE = (".py", ".rs", *_SCRIPTED)
_DATA = (
    ".json",
    ".toml",
    ".yml",
    ".yaml",
    ".sh",
    ".html",
    ".cfg",
    ".ini",
    ".service",
    ".tmpl",
    ".j2",
    "Dockerfile",
    "Makefile",
    "justfile",
)
_SILENT = ("specs/", "docs/", "vendor/")
_MAX_BYTES = 1_000_000
_TEST_RE = re.compile(
    r"(^|/)(tests?|__tests__|benches|[^/]*-tests?)/|(^|/)(test_[^/]*|conftest)\.py$"
    r"|(_test|_tests|\.test|\.spec)\.(rs|py|tsx?|jsx?|mjs)$|(^|/)tests?\.rs$"
)
_DEFINITIONS = {
    ".py": re.compile(r"^[ \t]*(?:async[ \t]+)?(?:def|class)[ \t]+(\w+)|^(\w+)[ \t]*(?::[^=\n]+)?=(?!=)", re.M),
    ".rs": re.compile(r"\b(?:fn|struct|enum|trait|union|const|static|type|mod|macro_rules!)[ \t]+(?:mut[ \t]+)?(\w+)"),
    "": re.compile(
        r"\b(?:function\*?|class|const|let|var|interface|type|enum)[ \t]+(\w+)"
        r"|^[ \t]+(?:(?:public|private|protected|static|async|get|set)[ \t]+)*(\w+)[ \t]*\([^;\n]*\)[^;\n=]*\{",
        re.M,
    ),
}
#: Imports and re-exports make a name visible; they do not use it.
_NOT_USES = {
    ".py": re.compile(
        r"^[ \t]*(?:from[ \t]+[\w.]+[ \t]+)?import[ \t]+(?:\([^)]*\)|[^\n]*)|^__all__[^=\n]*=[ \t]*[\[(][^\])]*[\])]"
        r"|^[ \t]*#[^\n]*",
        re.M,
    ),
    ".rs": re.compile(r"^[ \t]*(?:pub(?:\([^)]*\))?[ \t]+)?(?:use\b[^;]*;|mod[ \t]+\w+;)|//[^\n]*", re.M),
    "": re.compile(
        r"^[ \t]*import\b[^;'\"]*?\bfrom[ \t]*['\"][^'\"]*['\"]|^[ \t]*export[ \t]*(?:\*|\{[^}]*\})[^;\n]*"
        r"|^[ \t]*(?://|\*|/\*)[^\n]*",
        re.M,
    ),
}
_RUST_TESTS = re.compile(
    r"^(?P<indent>[ \t]*)#\[cfg\(test\)\][ \t]*\n(?:[ \t]*#\[[^\n]*\n)*[ \t]*(?:pub[ \t]+)?mod[ \t]+\w+[ \t]*\{", re.M
)


def _without_test_modules(text: str) -> str:
    """Rust text without its test modules; code written after a test module stays."""
    kept, at = [], 0
    for cut in _RUST_TESTS.finditer(text):
        if cut.start() < at:
            continue
        kept.append(text[at : cut.start()])
        if text.startswith("}", cut.end()):
            at = cut.end() + 1
            continue
        closing = re.compile(rf"\n{cut['indent']}\}}").search(text, cut.end())
        at = closing.end() if closing else len(text)
    return "".join([*kept, text[at:]])


_HOLDER = re.compile(r"\b(?:def|fn|function)[ \t]+(\w+)")
_WORD = re.compile(r"[A-Za-z_]\w*")
_MODULE = re.compile(
    r"""(?:\bfrom|\bimport|\brequire)[ \t]*\(?[ \t]*['"]([^'"]+)['"]|^[ \t]*import[ \t]+['"]([^'"]+)['"]""", re.M
)
_ENTRY_TARGET = re.compile(r"""['"][\w.]+:([\w.]+)['"]""")
_ROOT_FILE = re.compile(r"(?:\./)?((?:[\w@.-]+/)*[\w@.+-]+\.(?:tsx?|jsx?|mjs|cjs|html))")


def suffix_of(path: str) -> str:
    return PurePosixPath(path).suffix


def _family(path: str) -> str:
    return suffix_of(path) if suffix_of(path) in (".py", ".rs") else ""


class Tree:
    """The tracked files of one repository, their definitions and their uses."""

    def __init__(self, root: Path, consumers: tuple[Path, ...] = ()) -> None:
        self.root = root
        #: Checkouts of repositories that import this one's package.
        self.consumers = tuple(consumers)
        self.files = frozenset(p for p in git_text(root, ("ls-files", "-z")).split("\0") if p)
        self.directories = frozenset(str(parent) for p in self.files for parent in PurePosixPath(p).parents)
        self.by_name: dict[str, list[str]] = defaultdict(list)
        self._by_place: dict[str, list[tuple[int, str]]] = {}
        for path in self.files:
            self.by_name[PurePosixPath(path).name].append(path)

    def read(self, path: str) -> str:
        target = self.root / path
        try:
            if target.stat().st_size > _MAX_BYTES:
                return ""
            return target.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def find(self, written: str) -> list[str]:
        """Tracked paths a written path can mean: exact, or a suffix on a directory border."""
        written = written.strip("/").removeprefix("./")
        if written in self.files or written in self.directories:
            return [written]
        name = PurePosixPath(written).name
        found = [p for p in self.by_name.get(name, []) if p.endswith("/" + written)]
        return found or sorted(d for d in self.directories if d.endswith("/" + written))

    @cached_property
    def sources(self) -> dict[str, str]:
        """Every file that can call something: code and configuration, without tests, specs and notes."""
        wanted = (p for p in self.files if p.endswith((*CODE, *_DATA)))
        kept = (p for p in wanted if not p.startswith(_SILENT) and not _TEST_RE.search(p))
        return {p: self.read(p) for p in sorted(kept)}

    @cached_property
    def test_names(self) -> frozenset[str]:
        words: set[str] = set()
        for path in self.files:
            if path.endswith(CODE) and _TEST_RE.search(path):
                words.update(_WORD.findall(self.read(path)))
        return frozenset(words)

    @cached_property
    def _used(self) -> dict[str, list[str]]:
        """path -> every name it writes outside comments, imports, re-exports and its own test module."""
        return {path: _WORD.findall(text) for path, text in self._stripped.items()}

    @cached_property
    def _stripped(self) -> dict[str, str]:
        return {path: self._used_text(path) for path in self.sources}

    def _used_text(self, path: str) -> str:
        text = self.sources[path]
        if not path.endswith(CODE):
            return text
        if path.endswith(".rs"):
            text = _without_test_modules(text)
        return _NOT_USES[_family(path)].sub("", text)

    @cached_property
    def definitions(self) -> dict[str, list[tuple[str, int]]]:
        """name -> ``(path, offset)`` of every declaration in non-test code."""
        found: dict[str, list[tuple[str, int]]] = defaultdict(list)
        for path, text in self.sources.items():
            if path.endswith(CODE):
                for match in _DEFINITIONS[_family(path)].finditer(text):
                    name = next(g for g in match.groups() if g)
                    found[name].append((path, match.start()))
        return found

    @cached_property
    def words(self) -> dict[str, set[str]]:
        """path -> names it writes outside comments, imports and re-exports."""
        return {p: set(names) for p, names in self._used.items()}

    @cached_property
    def uses(self) -> dict[str, int]:
        """name -> how often it is written in caller text beyond its own declarations."""
        count: dict[str, int] = defaultdict(int)
        for path, names in self._used.items():
            for word in names:
                count[word] += 1
            if path.endswith(CODE):
                for match in _DEFINITIONS[_family(path)].finditer(self._stripped[path]):
                    count[next(g for g in match.groups() if g)] -= 1
        return count

    @cached_property
    def entry_names(self) -> frozenset[str]:
        """Functions that a package declares as a way in (``module:function``)."""
        names = {"main"}
        for path, text in self.sources.items():
            if path.endswith(("pyproject.toml", "setup.cfg")):
                names.update(t.rsplit(".", 1)[-1] for t in _ENTRY_TARGET.findall(text))
        return frozenset(names)

    def is_called(self, name: str) -> bool:
        """True when ``name`` is called from module level or from another declaration that is itself used."""
        calls = re.compile(rf"(?<!def )(?<!fn )(?<!function )(?<!class )\b{re.escape(name)}\b\s*\(")
        for path, text in self._stripped.items():
            if name not in text or not path.endswith(CODE):
                continue
            for call in calls.finditer(text):
                top_level = text[text.rfind("\n", 0, call.start()) + 1] not in " \t"
                holders = _HOLDER.findall(text, 0, call.start())
                holder = None if top_level or not holders else holders[-1]
                if holder is None or holder != name and (self.uses.get(holder, 0) > 0 or self.framework_called(holder)):
                    return True
        return False

    def handed_to(self, owner: str) -> str:
        """The outside package that runs objects of ``owner`` or of a class built on it, such as a protocol server."""
        built_on = re.compile(rf"^class[ \t]+(\w+)[ \t]*\([^)]*\b{re.escape(owner)}\b", re.M)
        classes = [owner, *(c for text in self.sources.values() if owner in text for c in built_on.findall(text))]
        return next((module for name in classes if (module := self._runner_of(name))), "")

    def _runner_of(self, owner: str) -> str:
        for path, text in self.sources.items():
            if owner not in text or not path.endswith(".py") or not re.search(rf"\b{re.escape(owner)}\b", text):
                continue
            for module in re.findall(r"^[ \t]*import[ \t]+(\w+)[ \t]*$", text, re.M):
                local = module in sys.stdlib_module_names or module in self.directories
                if not local and re.search(rf"\b{module}\.(?:run|serve)\w*\(", text):
                    return module
        return ""

    def framework_called(self, name: str) -> bool:
        """True when a declaration of ``name`` is registered or called by something a text search cannot see."""
        for path, offset in self.definitions.get(name, []):
            text = self.sources[path]
            start = text.rfind("\n", 0, offset) + 1
            if path.endswith(_SCRIPTED) and (_is_root(path) or "export default" in text[start : offset + 20]):
                return True
            above = text[:start].rstrip().rsplit("\n", 1)[-1].strip()
            if path.endswith(".py"):
                if "Protocol" in text[start : text.find("\n", start)]:
                    return True
                if _decorated(text, start) or (name.startswith("__") and name.endswith("__")):
                    return True
                if _in_subclass(text, start):
                    return True
                if name.startswith("pytest_"):
                    return True
            elif path.endswith(".rs"):
                if above.startswith("#[") or _in_trait_impl(text, start):
                    return True
        return False

    def only_a_module(self, name: str) -> bool:
        """True when every declaration of ``name`` is a Rust module, which is reached by path, not by call."""
        places = self.definitions.get(name, [])
        return bool(places) and all(self.sources[p].startswith("mod", o) for p, o in places)

    @cached_property
    def all_words(self) -> frozenset[str]:
        """Every name any text of the tree writes, comments included."""
        words: set[str] = set()
        for text in self.sources.values():
            words.update(_WORD.findall(text))
        return frozenset(words)

    @cached_property
    def names(self) -> Names:
        return Names(self.sources, self.definitions)

    @cached_property
    def _consumer_uses(self) -> list[dict[str, int]]:
        return [Tree(root).uses for root in self.consumers]

    def used_by_a_consumer(self, name: str) -> bool:
        return any(uses.get(name, 0) > 0 for uses in self._consumer_uses)

    def defining_files(self, name: str) -> list[str]:
        return sorted({path for path, _ in self.definitions.get(name, [])})

    def name_at(self, path: str, line: int) -> str | None:
        """The declaration that holds ``line`` of ``path``."""
        text = self.sources.get(path)
        if text is None or not path.endswith(CODE):
            return None
        starts = [0, *(m.end() for m in re.finditer("\n", text))]
        if line > len(starts):
            return None
        end = starts[line] if line < len(starts) else len(text)
        places = self._by_place.get(path)
        if places is None:
            found = _DEFINITIONS[_family(path)].finditer(text)
            places = self._by_place[path] = [(m.start(), next(g for g in m.groups() if g)) for m in found]
        index = bisect.bisect_left(places, (end,)) - 1
        return places[index][1] if index >= 0 else None

    def _imports(self, path: str) -> list[str]:
        """Files a script-language module imports or loads by a written module path."""
        if not path.endswith(_SCRIPTED):
            return []
        found = []
        for match in _MODULE.finditer(self.sources[path]):
            found += self._module(path, match.group(1) or match.group(2))
        return found

    def _module(self, importer: str, spec: str) -> list[str]:
        if spec.startswith("."):
            parts: list[str] = []
            for part in (*PurePosixPath(importer).parent.parts, *spec.split("/")):
                if part == "..":
                    parts = parts[:-1]
                elif part != ".":
                    parts.append(part)
            bases = ["/".join(parts)]
        elif spec.startswith(("@/", "~/")):
            bases = [f"src/{spec[2:]}", spec[2:]]
        else:
            bases = [spec, f"src/{spec}"]
        for base in bases:
            stem = re.sub(r"\.(js|jsx|mjs)$", "", base)
            for candidate in (base, *(stem + e for e in _SCRIPTED), *(f"{base}/index{e}" for e in _SCRIPTED)):
                if candidate in self.sources:
                    return [candidate]
        return []

    @cached_property
    def loaded_scripts(self) -> frozenset[str]:
        """Script modules that an entry point, a manifest, a page or a build file loads, directly or through others."""
        roots = {p for p in self.sources if p.endswith(_SCRIPTED) and _is_root(p)}
        for path, text in self.sources.items():
            if path.endswith((*_DATA, ".config.js", ".config.ts", ".config.mjs")):
                base = PurePosixPath(path).parent
                for written in _ROOT_FILE.findall(text):
                    target = str(base / written).replace("/dist/", "/src/").removeprefix("dist/")
                    for candidate in (str(base / written), target, written, "src/" + written.removeprefix("dist/")):
                        candidate = posixpath.normpath(candidate)
                        stem = candidate.rsplit(".", 1)[0]
                        roots.update(c for c in (candidate, stem + ".ts", stem + ".tsx") if c in self.sources)
        seen, queue = set(roots), list(roots)
        while queue:
            path = queue.pop()
            for target in self._imports(path) if path.endswith(_SCRIPTED) else self._module_refs(path):
                if target not in seen:
                    seen.add(target)
                    queue.append(target)
        return frozenset(seen)

    def _module_refs(self, path: str) -> list[str]:
        """Modules a page loads."""
        if not path.endswith(".html"):
            return []
        base = PurePosixPath(path).parent
        found = []
        for written in re.findall(r"""src=['"]/?([^'"]+)['"]""", self.sources[path]):
            found += [c for c in (posixpath.normpath(str(base / written)), written) if c in self.sources]
        return found


def _is_root(path: str) -> bool:
    """Files a framework or tool loads by position: routes, scripts, configuration."""
    name = PurePosixPath(path).name
    routed = path.startswith(("src/app/", "app/", "pages/", "src/pages/", "scripts/", "plugins/"))
    return routed or ".config." in name or name.startswith((".", "main.", "worker.", "sw.")) or ".worker." in name


def _in_trait_impl(text: str, offset: int) -> bool:
    """True when ``offset`` lies inside an ``impl Trait for Type`` block."""
    for match in re.finditer(r"^([ \t]*)(?:unsafe[ \t]+)?impl\b[^\n{;]*\bfor\b", text[:offset], re.M):
        closing = re.compile(r"^" + match.group(1) + r"\}", re.M).search(text, match.end())
        if closing is None or closing.start() > offset:
            return True
    return False


def _in_subclass(text: str, offset: int) -> bool:
    """True when ``offset`` starts a method of a class that has bases, which may call it by name."""
    line = text[offset : text.find("\n", offset) % (len(text) + 1)]
    indent = len(line) - len(line.lstrip())
    if not indent:
        return False
    owners = [
        m for m in re.finditer(r"^([ \t]*)class[ \t]+\w+[ \t]*(\()?", text[:offset], re.M) if len(m.group(1)) < indent
    ]
    return bool(owners) and owners[-1].group(2) is not None


def _decorated(text: str, offset: int) -> bool:
    """True when the declaration at ``offset`` stands under a decorator, which may register it."""
    line = text[offset : text.find("\n", offset) % (len(text) + 1)]
    indent = len(line) - len(line.lstrip())
    for above in reversed(text[:offset].rstrip().split("\n")[-40:]):
        bare = above.lstrip()
        if len(above) - len(bare) == indent and not bare.startswith((")", "]", "}")):
            return bare.startswith("@")
        if len(above) - len(bare) < indent:
            return False
    return False


def is_test_path(path: str) -> bool:
    """True for a file that holds tests and no behaviour."""
    return bool(_TEST_RE.search(path))


def declared_in(path: str, text: str) -> list[str]:
    """The names ``path`` declares, read from ``text``."""
    return [next(g for g in m.groups() if g) for m in _DEFINITIONS[_family(path)].finditer(text)]
