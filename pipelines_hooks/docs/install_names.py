"""install-names: an install or start command names only a package that this repository publishes.

``uvx X`` and ``npx X`` take a package name, not a command name. A page that names a command of
this repository, or a package that a stranger owns, makes the reader run foreign code. The gate
reads the commands in the tracked documents, skills, manifests and configuration examples, in
fenced blocks, tables, running text and in ``command``/``args`` pairs. It judges only names of this
repository: its own name, its packages and their commands. Such a name must be a package of this
repository, and the package must be published under our account:

* ``COMMAND_IS_NOT_A_PACKAGE``: the name is a command or the repository, not a package of it;
* ``PACKAGE_NOT_OURS``: the package index serves the name for another owner;
* ``PACKAGE_NOT_PUBLISHED``: the index does not know the name. The change that sets a new version of
  an unpublished package may name it, because its merge publishes the package. The first push of a
  new repository is such a change.

A direct reference to the repository (``git+https://...``) and every package of another project
pass. The owner on PyPI is the owner of the shared connector SDK; on npm the package must link to
this repository. An index that gives no answer gives no verdict.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import tomllib
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote

from pipelines_hooks.core.baseref import upstream_base
from pipelines_hooks.core.distributions import SDK, distribution, normalized
from pipelines_hooks.core.errors import CannotRun, Unavailable
from pipelines_hooks.core.gitenv import git_text, nul_split, run_git

GATE = "install-names"
COMMAND_IS_NOT_A_PACKAGE = "COMMAND_IS_NOT_A_PACKAGE"
PACKAGE_NOT_OURS = "PACKAGE_NOT_OURS"
PACKAGE_NOT_PUBLISHED = "PACKAGE_NOT_PUBLISHED"

PYPI = "pypi"
NPM = "npm"
_INDEX = {PYPI: "https://pypi.org/pypi/{}/json", NPM: "https://registry.npmjs.org/{}"}
_TIMEOUT_SECONDS = 20

_READ = frozenset({".md", ".mdx", ".rst", ".txt", ".html", ".json", ".jsonc", ".yaml", ".yml", ".toml", ".example"})
#: History, requirements and test data name commands without telling a reader to run them.
_NOT_READ = re.compile(r"(?:^|/)(?:CHANGELOG\.md|specs/|tests?/|\.github/|node_modules/|[^/]*lock[^/]*$)")

#: How many positionals of an installer are packages.
ALL, FIRST, NONE = "all", "first", "none"
#: Each installer: its words, its index, and which of its positionals are packages.
_INSTALLERS = (
    (("uv", "pip", "install"), PYPI, ALL),
    (("uv", "tool", "install"), PYPI, FIRST),
    (("uv", "tool", "run"), PYPI, FIRST),
    (("uv", "run"), PYPI, NONE),
    (("uv", "add"), PYPI, ALL),
    (("uvx",), PYPI, FIRST),
    (("pip", "install"), PYPI, ALL),
    (("pip3", "install"), PYPI, ALL),
    (("pipx", "install"), PYPI, ALL),
    (("pipx", "run"), PYPI, FIRST),
    (("poetry", "add"), PYPI, ALL),
    (("npx",), NPM, FIRST),
    (("bunx",), NPM, FIRST),
    (("npm", "exec"), NPM, FIRST),
    (("npm", "install"), NPM, ALL),
    (("npm", "i"), NPM, ALL),
    (("pnpm", "add"), NPM, ALL),
    (("pnpm", "dlx"), NPM, FIRST),
    (("yarn", "add"), NPM, ALL),
    (("yarn", "dlx"), NPM, FIRST),
)
#: Options whose value is itself a package; after each but ``--with`` the first positional is a command.
_PACKAGE_OPTIONS = frozenset({"--from", "--spec", "--package", "--with"})
#: Options with a value that is no package.
_VALUE_OPTIONS = frozenset(
    {"-r", "--requirement", "-c", "--constraint", "-e", "--editable", "-p", "--python", "-t", "--target"}
    | {"-i", "--index-url", "--extra-index-url", "--index", "--default-index", "-f", "--find-links", "--group"}
    | {"--extra", "--registry", "--prefix", "--directory", "--project", "--env-file", "--cache-dir", "--with-editable"}
)

_WORDS = sorted({words[0] for words, _, _ in _INSTALLERS}, key=len, reverse=True)
_START = re.compile(rf"(?<![\w./@-])(?:{'|'.join(_WORDS)})(?=\s)")
_END = re.compile(r"&&|[|;`\n]|<(?=[/a-zA-Z])|\s[>#]")
_NAME = re.compile(r"(@[a-z0-9][\w.-]*/)?([A-Za-z0-9][\w.-]*?)(?:\[[^\]]*\])?(?:(?:[=<>!~]=?|@).*)?")
_FLOW = r"""(?:"[^"]*"|'[^']*'|[^\]"'])*"""
_PAIR_COMMAND = re.compile(rf"""["']?command["']?\s*[:=]\s*["']?({"|".join(_WORDS)})["']?\s*(?=[,\n}}]|$)""")
_PAIR_ARGS = re.compile(rf"""["']?args["']?\s*[:=]\s*(?:\[(?P<flow>{_FLOW})\]|(?P<block>(?:\s*\n\s*-\s+.+)+))""")
_PAIR_LIST = re.compile(rf"""["']?command["']?\s*[:=]\s*\[({_FLOW})\]""")
_ITEM = re.compile(r"""(?:^|,)\s*(?:"([^"]*)"|'([^']*)')""", re.MULTILINE)
_NEAR = 600


@dataclass(frozen=True)
class Named:
    """One package name that a command in one line gives to an installer."""

    path: str
    line: int
    index: str
    name: str


@dataclass(frozen=True)
class Refusal:
    """One command that must not be published."""

    named: Named
    code: str
    detail: str

    @property
    def text(self) -> str:
        """The one printed line of the refusal."""
        return f"{self.named.path}:{self.named.line}: {self.code}: {self.named.name}: {self.detail}"


@dataclass(frozen=True)
class Own:
    """The names of this repository: its packages by index, and every other name that belongs to it."""

    repository: str
    packages: dict[str, dict[str, str]]
    others: dict[str, str]


def _installer(words: list[str]) -> tuple[int, str, str] | None:
    for known, index, taken in _INSTALLERS:
        if tuple(words[: len(known)]) == known:
            return len(known), index, taken
    return None


def packages_in(words: list[str]) -> Iterator[tuple[str, str]]:
    """The index and the bare name of every package that one split command names."""
    found = _installer(words)
    if found is None:
        return
    start, index, taken = found
    packages = _PACKAGE_OPTIONS | ({"-p"} if index == NPM else set())
    rest = words[start:]
    while rest:
        word = rest.pop(0)
        if not word.startswith("-"):
            if taken != NONE and _bare(word):
                yield index, _bare(word)
            if taken != ALL:
                return
            continue
        option, has_value, value = word.partition("=")
        if not has_value and option in packages | _VALUE_OPTIONS:
            value = rest.pop(0) if rest else ""
        if option in packages:
            yield from ((index, name) for name in map(_bare, value.split(",")) if name)
            if option != "--with" and taken == FIRST:
                taken = NONE


def _bare(word: str) -> str:
    """The package name of a requirement without extras and version; empty for a path, URL or placeholder."""
    if "://" in word:
        return ""
    match = _NAME.fullmatch(word.strip().rstrip(".,:)"))
    return (match.group(1) or "") + match.group(2) if match else ""


def _split(command: str) -> list[str]:
    try:
        return shlex.split(command)
    except ValueError:
        return command.replace('"', " ").replace("'", " ").split()


def _in_lines(text: str) -> Iterator[tuple[int, list[str]]]:
    joined = re.sub(r"\\\n", "  ", text)
    for match in _START.finditer(joined):
        end = _END.search(joined, match.end())
        yield match.start(), _split(joined[match.start() : end.start() if end else len(joined)])


def _items(flow: str) -> list[str]:
    return [one or two for one, two in _ITEM.findall(flow)]


def _in_pairs(text: str) -> Iterator[tuple[int, list[str]]]:
    """The ``command`` and ``args`` of one JSON, TOML or YAML entry, in either order, or a ``command`` list."""
    for match in _PAIR_LIST.finditer(text):
        yield match.start(), _items(match.group(1))
    for match in _PAIR_COMMAND.finditer(text):
        after = re.split(r"\}|\n\s*\n", text[match.end() : match.end() + _NEAR], maxsplit=1)[0]
        begin = max(0, match.start() - _NEAR)
        before = re.split(r"\{|\n\s*\n", text[begin : match.start()])[-1]
        args = _PAIR_ARGS.search(after) or _PAIR_ARGS.search(before)
        if args is None:
            continue
        if args.group("flow") is not None:
            items = _items(args.group("flow"))
        else:
            items = [line.strip()[1:].strip().strip("\"'") for line in args.group("block").strip().splitlines()]
        yield match.start(), [match.group(1), *items]


def named_packages(path: str, text: str) -> list[Named]:
    """Every package that a command in ``text`` names, once for each line."""
    found = {
        Named(path, text.count("\n", 0, at) + 1, index, name)
        for at, words in (*_in_lines(text), *_in_pairs(text))
        for index, name in packages_in(words)
    }
    return sorted(found, key=lambda named: (named.line, named.name))


def _manifests(root: Path, files: Iterable[str]) -> Iterator[tuple[str, str, Iterable[str]]]:
    """The index, the package name and the commands of every package that the repository declares."""
    for path in files:
        file = PurePosixPath(path)
        if _NOT_READ.search(path) or file.name not in {"pyproject.toml", "package.json"}:
            continue
        text = (root / path).read_text(encoding="utf-8")
        if file.name == "pyproject.toml":
            project = tomllib.loads(text).get("project", {})
            if project.get("name"):
                yield PYPI, str(project["name"]), project.get("scripts", {})
            continue
        package = json.loads(text)
        if package.get("name") and not package.get("private"):
            commands = package.get("bin") or {}
            yield NPM, str(package["name"]), commands if isinstance(commands, dict) else ()


def own_names(root: Path, files: Iterable[str]) -> Own:
    """The repository's name, its packages and their commands."""
    remote = run_git(root, ("remote", "get-url", "origin")).stdout.strip().removesuffix(".git").rstrip("/")
    repository = re.split(r"[/:]", remote)[-1] if remote else root.resolve().name
    packages: dict[str, dict[str, str]] = {PYPI: {}, NPM: {}}
    others = {normalized(repository): ""}
    for index, name, commands in _manifests(root, files):
        packages[index][normalized(name)] = name
        others.update({normalized(command): name for command in commands})
    return Own(repository, packages, others)


def fetch(index: str, name: str) -> dict[str, Any] | None:
    """What the package index says about ``name``; ``None`` when it does not know the name."""
    url = _INDEX[index].format(quote(name, safe="@"))
    request = urllib.request.Request(url, headers={"User-Agent": "pipelines-hook"})
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as answer:  # noqa: S310 - https, fixed hosts
            return dict(json.load(answer))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise Unavailable(f"{GATE}: the package index answered {exc.code} for {name}") from exc
    except (OSError, ValueError) as exc:
        raise Unavailable(f"{GATE}: the package index gave no answer for {name}: {exc}") from exc


def _owners(document: dict[str, Any]) -> set[str]:
    roles = (document.get("ownership") or {}).get("roles") or []
    return {str(role.get("user")).casefold() for role in roles if role.get("role") == "Owner"}


def _ours(index: str, document: dict[str, Any], own: Own, ask: Callable[[str, str], dict[str, Any] | None]) -> bool:
    if index == NPM:
        link = document.get("repository") or ""
        url = str(link.get("url", "") if isinstance(link, dict) else link).casefold().removesuffix(".git")
        return url.endswith(f"github.com/knuckles-team/{own.repository.casefold()}")
    sdk = ask(PYPI, distribution(SDK))
    if sdk is None or not _owners(sdk) or not _owners(document):
        raise Unavailable(f"{GATE}: the package index names no owner")
    return bool(_owners(sdk) & _owners(document))


def _first_release(root: Path, index: str, name: str, files: Iterable[str]) -> bool:
    """Whether this change sets the version of the package that declares ``name``.

    In a repository without a remote branch nothing is published, so its first push sets every version.
    A checkout that has a remote branch but not the base does not show the change, and the answer is no.
    """
    base = upstream_base(root, None)
    if base is None and git_text(root, ("for-each-ref", "--count=1", "refs/remotes")).strip():
        return False
    manifest = "pyproject.toml" if index == PYPI else "package.json"

    def declared(text: str) -> tuple[str, object]:
        data = tomllib.loads(text).get("project", {}) if index == PYPI else json.loads(text)
        return normalized(str(data.get("name", ""))), data.get("version")

    for path in files:
        if PurePosixPath(path).name != manifest or _NOT_READ.search(path):
            continue
        now, version = declared((root / path).read_text(encoding="utf-8"))
        if now != normalized(name) or version is None:
            continue
        if base is None:
            return True
        old = run_git(root, ("show", f"{base}:{path}"))
        return old.returncode != 0 or declared(old.stdout)[1] != version
    return False


def refusals(root: Path, ask: Callable[[str, str], dict[str, Any] | None] = fetch) -> tuple[int, list[Refusal]]:
    """The number of judged commands and every refused one."""
    files = nul_split(git_text(root, ("ls-files", "-z")))
    own = own_names(root, files)
    answers: dict[tuple[str, str], dict[str, Any] | None] = {}

    def once(index: str, name: str) -> dict[str, Any] | None:
        if (index, name) not in answers:
            answers[index, name] = ask(index, name)
        return answers[index, name]

    judged, refused = 0, []
    for path in files:
        file = root / path
        if PurePosixPath(path).suffix not in _READ or _NOT_READ.search(path) or file.is_symlink() or not file.is_file():
            continue
        for named in named_packages(path, file.read_text(encoding="utf-8", errors="replace")):
            key = normalized(named.name)
            package = own.packages[named.index].get(key)
            if package is None and key not in own.others:
                continue
            judged += 1
            if package is None:
                right = own.others[key] or next(iter(own.packages[named.index].values()), "")
                option = "--from" if named.index == PYPI else "--package"
                hint = f"; name the package with {option} {right}" if right else ""
                refused.append(
                    Refusal(named, COMMAND_IS_NOT_A_PACKAGE, f"no package of this repository has this name{hint}")
                )
                continue
            document = once(named.index, package)
            if document is None:
                if not _first_release(root, named.index, package, files):
                    detail = (
                        "the package index does not know it, so anybody can take the name; install from the repository"
                    )
                    refused.append(Refusal(named, PACKAGE_NOT_PUBLISHED, detail))
            elif not _ours(named.index, document, own, once):
                refused.append(
                    Refusal(named, PACKAGE_NOT_OURS, "somebody else owns this package; install from the repository")
                )
    return judged, refused


def main(argv: list[str]) -> int:
    """One line for each refused command, exit 1 on any."""
    parser = argparse.ArgumentParser(prog=GATE, description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args, _ = parser.parse_known_args(argv)
    try:
        judged, refused = refusals(args.root)
    except (tomllib.TOMLDecodeError, json.JSONDecodeError, UnicodeError) as exc:
        raise CannotRun(f"{GATE}: a package manifest is not readable: {exc}") from exc
    for refusal in refused:
        print(f"{GATE}: {refusal.text}")
    print(f"{GATE}: {judged} install command(s) name a package of this repository; {len(refused)} refused")
    return 1 if refused else 0
