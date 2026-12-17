"""connector-stamp-source: name the exact source commit in a connector wheel's own metadata (PIPE-RELEASE-R019.1).

    pipelines-connector stamp-source [--root R] [--expect SHA] [--tag vX.Y.Z] [--remote NAME]

A connector release is recorded from the wheel alone, so the wheel must say which commit built it.
Before the build, this command writes three entries into the ``[project.urls]`` table of the build
tree's ``pyproject.toml`` (the same build-tree stamp as ``version set``; nothing is committed):

PyPI refuses a Project-URL whose value is not an http(s) URL, so every value is one:

* ``Commit``: ``<Source>/commit/<digest>`` with the 40 or 64 lowercase hex digest of ``HEAD``;
* ``Source``: the public repository URL (``https://github.com/<owner>/<repo>``) of the configured remote;
* ``Tag``: ``<Source>/releases/tag/<tag>`` with the release tag (``v<version>`` unless given).

It refuses (exit 2, ``CANNOT RUN``) when ``HEAD`` is unknown or differs from ``--expect``, when the tree
differs from ``HEAD`` beyond the release's own stamps (the ``version`` line, the three entries, the generated
ontology artifacts and the contract checkout), when the remote is missing, credentialed or not a public
GitHub repository, or when the tag does not name the project version. A second run is a no-op.
"""

from __future__ import annotations

import argparse
import datetime
import re
import subprocess
import tomllib
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from autoversioner import AutoversionerError, plan
from autoversioner.tree import MAX_DEPTH, SKIP_DIRS, Tree

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import GIT_TIMEOUT_SECONDS, git_text, run_git, sanitized_env

__all__ = ["ENTRIES", "stamp_source"]

ENTRIES = ("Commit", "Source", "Tag")
PUBLIC_HOST = "github.com"
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_TAG = re.compile(r"v(\d+\.\d+\.\d+)")
_SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
#: Untracked or modified paths the release itself generates before the build.
_GENERATED = re.compile(r"[^/]+/ontology/(?:shapes/connector\.shacl\.ttl|certification\.json)")
_CONTRACT = ".pipeline-contract/"
_PROBE_SECONDS = 20


def _head(root: Path) -> str:
    result = run_git(root, ["rev-parse", "--verify", "--quiet", "HEAD^{commit}"])
    head = result.stdout.strip()
    if result.returncode != 0 or not _COMMIT.fullmatch(head):
        raise CannotRun("the source commit is unknown: HEAD is not a commit")
    return head


def _project(text: str) -> dict:
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise CannotRun(f"pyproject.toml is not valid TOML: {exc}") from exc
    project = data.get("project")
    if not isinstance(project, dict):
        raise CannotRun("pyproject.toml has no [project] table")
    return data


def _without_stamps(text: str) -> dict:
    """The parsed project with the release's own stamps (version, three url entries) removed."""
    data = _project(text)
    project = data["project"]
    project.pop("version", None)
    urls = project.get("urls")
    if isinstance(urls, dict):
        for key in [k for k in urls if k.lower() in {e.lower() for e in ENTRIES}]:
            del urls[key]
        if not urls:
            del project["urls"]
    return data


def _status_paths(root: Path) -> list[tuple[str, str]]:
    result = run_git(root, ["status", "--porcelain=v1", "-z", "--untracked-files=all"])
    if result.returncode != 0:
        raise CannotRun(f"git status failed: {result.stderr.strip()}")
    fields = result.stdout.split("\0")
    entries: list[tuple[str, str]] = []
    index = 0
    while index < len(fields) and fields[index]:
        code, path = fields[index][:2], fields[index][3:]
        entries.append((code, path))
        index += 2 if "R" in code or "C" in code else 1
    return entries


class _HeadTree(Tree):
    """The files of ``HEAD`` as autoversioner reads a repository, so a plan can be made from the committed tree."""

    def __init__(self, root: Path) -> None:
        self._root = root
        self._names: list[str] | None = None

    def _git(self, *args: str) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(
            ["git", *args], cwd=str(self._root), env=sanitized_env(), capture_output=True, timeout=GIT_TIMEOUT_SECONDS, check=False
        )

    def read(self, rel: str) -> bytes | None:
        done = self._git("cat-file", "blob", f"HEAD:{rel}")
        return done.stdout if done.returncode == 0 else None

    def files(self) -> list[str]:
        if self._names is None:
            listed = self._git("ls-tree", "-r", "--name-only", "-z", "HEAD")
            names = [name for name in listed.stdout.decode("utf-8", "surrogateescape").split("\0") if name]
            self._names = sorted(
                name
                for name in names
                if not SKIP_DIRS & set(PurePosixPath(name).parts[:-1]) and len(PurePosixPath(name).parts) - 1 <= MAX_DEPTH
            )
        return self._names


def _release_date(root: Path, version: str) -> str:
    """The date the release heading in the build tree carries, else today (UTC)."""
    heading = re.compile(rf"^## \[{re.escape(version)}\] - (\d{{4}}-\d{{2}}-\d{{2}})$", re.MULTILINE)
    for path in sorted(root.glob("*.md")):
        found = heading.search(path.read_text(encoding="utf-8", errors="replace"))
        if found:
            return found.group(1)
    return datetime.datetime.now(datetime.UTC).date().isoformat()


def _version_edits(root: Path) -> dict[str, bytes]:
    """What autoversioner makes of ``HEAD`` for the version the build tree names: path to the exact bytes.

    ``version set`` writes the tag's version into every place that carries it. Those files differ from ``HEAD``
    by exactly this plan and by nothing else, so a changed file is a release stamp only when it equals it.
    """
    try:
        version = _project((root / "pyproject.toml").read_text(encoding="utf-8"))["project"].get("version")
        if not isinstance(version, str):
            return {}
        made = plan(_HeadTree(root), version, repair=True, date=_release_date(root, version))
    except (AutoversionerError, CannotRun, OSError, UnicodeError):
        return {}
    return {edit.path: edit.after for edit in made.edits}


def _require_clean(root: Path) -> None:
    """The tree equals ``HEAD`` apart from the release's own stamps."""
    stray: list[str] = []
    edits = _version_edits(root)
    for code, path in _status_paths(root):
        if code == "??" and path.startswith(_CONTRACT):
            continue
        if _GENERATED.fullmatch(path):
            continue
        if path in edits and path != "pyproject.toml" and code.strip() == "M" and (root / path).read_bytes() == edits[path]:
            continue
        if path == "pyproject.toml" and code.strip() == "M":
            head_text = git_text(root, ["show", "HEAD:pyproject.toml"])
            if _without_stamps(head_text) == _without_stamps((root / path).read_text(encoding="utf-8")):
                continue
        stray.append(path)
    if stray:
        shown = ", ".join(sorted(stray)[:5]) + (" ..." if len(stray) > 5 else "")
        raise CannotRun(f"the tree differs from HEAD beyond the release's own stamps: {shown}")


def public_source_url(remote: str) -> str:
    """The credential-free public repository URL a git remote names; anything else refuses."""
    text = remote.strip()
    if "://" in text:
        parts = urlsplit(text)
        scheme, userinfo, host, path = parts.scheme, parts.username, (parts.hostname or "").lower(), parts.path
        if parts.password is not None or (userinfo and not (scheme == "ssh" and userinfo == "git")):
            raise CannotRun("the repository remote carries credentials; refusing to publish it")
        if scheme not in {"https", "ssh"}:
            raise CannotRun(f"the repository remote scheme {scheme!r} is not a public https or ssh address")
    else:
        match = re.fullmatch(r"git@([^:/\s]+):(.+)", text)
        if not match:
            raise CannotRun("the repository remote is not a recognised address")
        host, path = match.group(1).lower(), "/" + match.group(2)
    if host != PUBLIC_HOST:
        raise CannotRun(f"the repository remote host {host!r} is not a public host")
    names = [name for name in path.strip("/").removesuffix(".git").split("/") if name]
    if len(names) != 2 or not all(_SLUG.fullmatch(name) for name in names):
        raise CannotRun("the repository remote does not name one owner and one repository")
    return f"https://{PUBLIC_HOST}/{names[0]}/{names[1]}"


def probe_public(url: str) -> bool:
    """Whether an anonymous request reaches the repository: a private repository answers 404."""
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "pipelines-connector"})
    try:
        with urllib.request.urlopen(request, timeout=_PROBE_SECONDS) as response:  # noqa: S310 - https, fixed host
            return 200 <= response.status < 300
    except urllib.error.HTTPError as exc:
        if exc.code in {403, 404, 410}:
            return False
        raise CannotRun(f"could not tell whether {url} is public: HTTP {exc.code}") from exc
    except (urllib.error.URLError, OSError) as exc:
        raise CannotRun(f"could not tell whether {url} is public: {exc}") from exc


def _urls_block(lines: list[str]) -> tuple[int, int] | None:
    start = next((i for i, line in enumerate(lines) if line.strip() == "[project.urls]"), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith("[")), len(lines))
    return start, end


def _with_entries(text: str, entries: dict[str, str]) -> str:
    data = _project(text)
    lines = text.splitlines(keepends=True)
    block = _urls_block(lines)
    if block is None and "urls" in data["project"]:
        raise CannotRun("[project] declares urls inline; declare them in a [project.urls] table")
    new = [f'{key} = "{value}"\n' for key, value in entries.items()]
    if block is None:
        body = text if text.endswith("\n") else text + "\n"
        return body + "\n[project.urls]\n" + "".join(new)
    start, end = block
    names = {entry.lower() for entry in entries}
    kept = [line for line in lines[start + 1 : end] if line.partition("=")[0].strip().strip("\"'").lower() not in names]
    while kept and not kept[-1].strip():
        kept.pop()
    gap = ["\n"] if end < len(lines) else []
    return "".join(lines[: start + 1] + kept + new + gap + lines[end:])


def stamp_source(
    root: Path,
    *,
    expect: str = "",
    tag: str = "",
    remote: str = "origin",
    is_public: Callable[[str], bool] = probe_public,
) -> dict[str, str]:
    """Write ``Commit``, ``Source`` and ``Tag`` into the build tree's ``[project.urls]``; returns them."""
    head = _head(root)
    if expect and head != expect:
        raise CannotRun(f"the checked-out commit {head} is not the commit being built ({expect})")
    _require_clean(root)
    pyproject = root / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    version = _project(text)["project"].get("version")
    if not isinstance(version, str):
        raise CannotRun("pyproject.toml has no static [project] version")
    tag = tag or f"v{version}"
    match = _TAG.fullmatch(tag)
    if not match or match.group(1) != version:
        raise CannotRun(f"the tag {tag!r} does not name the project version {version}")
    result = run_git(root, ["remote", "get-url", remote])
    if result.returncode != 0 or not result.stdout.strip():
        raise CannotRun(f"the repository has no remote {remote!r}")
    source = public_source_url(result.stdout)
    if not is_public(source):
        raise CannotRun(f"{source} is not a public repository")
    entries = {"Commit": f"{source}/commit/{head}", "Source": source, "Tag": f"{source}/releases/tag/{tag}"}
    stamped = _with_entries(text, entries)
    urls = _project(stamped)["project"].get("urls", {})
    if any(urls.get(key) != value for key, value in entries.items()):
        raise CannotRun("the stamp did not land in [project.urls]")
    if stamped != text:
        pyproject.write_text(stamped, encoding="utf-8")
    return entries


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="connector-stamp-source", description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--expect", default="", help="the commit being built; HEAD must equal it")
    parser.add_argument("--tag", default="", help="the release tag (default v<project version>)")
    parser.add_argument("--remote", default="origin")
    args = parser.parse_args(argv)
    entries = stamp_source(args.root, expect=args.expect, tag=args.tag, remote=args.remote)
    for key, value in entries.items():
        print(f"{key}: {value}")
    return 0
