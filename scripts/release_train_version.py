"""Release-train version planning: bump kinds, next versions, dev versions, stamp overlays.

PIPE-RELEASE-R034. Every subcommand is pure: it reads arguments or stdin and prints one
verdict. It never calls git, the network or the bump tool itself; the weekly lane feeds it
``git log`` output and feeds the verdict to ``bump2version``.

    kind      conventional-commit records on stdin -> ``major``, ``minor``, ``patch`` or ``none``
    next      ``--current-version X.Y.Z --kind K`` -> the version K bumps the current version to
    dev       ``--current-version C --kind K --count N`` -> ``X.Y.Z.devN`` (PEP 440, base = next)
    overlay   ``--config bumpversion.cfg --out PATH`` -> a bump2version config that can stamp
              dev versions (commit and tag off; parse accepts the PEP 440 ``.devN`` and the
              semver ``-devN`` spellings, serialize writes the semver spelling into files)

Commit records on stdin are ``git log --format=%H%x1f%B%x00``: the SHA, a unit separator,
the full commit message, and a NUL between records. The kind rules: a ``!`` after the type
or a ``BREAKING CHANGE`` / ``BREAKING-CHANGE`` marker in the message is major; otherwise
``feat`` is minor; otherwise ``fix`` and ``perf`` are patch; anything else never bumps.
The dev base is the version the next stable cut would compute from the same records, so a
dev stream and the stable cut that follows it never disagree (``none`` falls back to the
patch base, keeping the dev stream flowing when nothing bumps yet).
The stamp step feeds ``bump2version --new-version`` the PEP 440 string ``dev`` prints; the
overlay's serialize writes the semver spelling into the package manifests, and the build
reads it back as PEP 440 in the wheel metadata, so both spellings name one version.
"""

from __future__ import annotations

import argparse
import configparser
import re
import sys

RELEASE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
SUBJECT = re.compile(r"^(?P<type>[A-Za-z]+)(\([^)]*\))?(?P<breaking>!?):")
BREAKING_MARKERS = ("BREAKING CHANGE:", "BREAKING-CHANGE:")
#: The dev parse accepts both spellings of the same dev suffix: the PEP 440 ``.devN`` the
#: lane carries and the semver ``-devN`` the package manifests require.
DEV_PARSE = r"(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)(?:[-.]dev(?P<dev>\d+))?"
#: The dev serialize writes the semver ``-devN`` spelling into the files, because a package
#: manifest refuses the PEP 440 dot form; the plain line stays last, so a version without a
#: dev suffix still serializes plain (bump2version keeps the last complete format).
DEV_SERIALIZE = ["{major}.{minor}.{patch}-dev{dev}", "{major}.{minor}.{patch}"]
#: The bump kinds, ranked. ``none`` ranks below every bumping kind.
RANK = {"none": 0, "major": 3, "minor": 2, "patch": 1}


def records(text: str) -> list[tuple[str, str]]:
    """Split ``git log --format=%H%x1f%B%x00`` output into (sha, message) pairs."""
    parsed: list[tuple[str, str]] = []
    for record in text.split("\x00"):
        record = record.strip("\n")
        if not record:
            continue
        sha, _, message = record.partition("\x1f")
        parsed.append((sha.strip(), message))
    return parsed


def classify(text: str) -> str:
    """The bump kind of a set of conventional-commit records: major, minor, patch or none."""
    kind = "none"
    for _, message in records(text):
        message_kind = "none"
        lines = message.splitlines()
        subject = lines[0] if lines else ""
        match = SUBJECT.match(subject)
        if match:
            commit_type = match["type"].lower()
            if match["breaking"] == "!":
                message_kind = "major"
            elif commit_type == "feat":
                message_kind = "minor"
            elif commit_type in {"fix", "perf"}:
                message_kind = "patch"
        if any(marker in message for marker in BREAKING_MARKERS):
            message_kind = "major"
        if RANK[message_kind] > RANK[kind]:
            kind = message_kind
    return kind


def parse_version(current: str) -> tuple[int, int, int]:
    match = RELEASE.match(current.strip())
    if match is None:
        raise ValueError(f"current version {current!r} is not MAJOR.MINOR.PATCH")
    return int(match[1]), int(match[2]), int(match[3])


def next_version(current: str, kind: str) -> str:
    """The version ``kind`` bumps ``current`` to, with bump2version's arithmetic."""
    major, minor, patch = parse_version(current)
    if kind == "major":
        return f"{major + 1}.0.0"
    if kind == "minor":
        return f"{major}.{minor + 1}.0"
    if kind == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise ValueError(f"kind {kind!r} does not bump; a none kind means nothing to release")


def dev_version(current: str, kind: str, count: int) -> str:
    """The PEP 440 dev version of one commit range: the next stable base plus ``.devN``."""
    if count < 0:
        raise ValueError(f"commit count {count} is negative")
    base = next_version(current, "patch" if kind == "none" else kind)
    return f"{base}.dev{count}"


def overlay(config_path: str, out_path: str) -> str:
    """Write a bump2version config that stamps PEP 440 dev versions, from the repo config.

    The repo config's parse cannot hold a ``.devN`` suffix (bump2version would normalize it
    away), so the overlay swaps in a dev-aware parse and serialize pair, turns commit and
    tag off (a dev stamp feeds a build, never a commit) and drops the ``part`` sections a
    dev stamp does not need. The file sections -- the single source of where the version
    lives -- are copied verbatim.
    """
    parser = configparser.ConfigParser(delimiters=("=",), strict=False)
    parser.read(config_path, encoding="utf-8")
    if "bumpversion" not in parser:
        raise ValueError(f"{config_path} has no [bumpversion] section")
    out = configparser.ConfigParser(delimiters=("=",), strict=False)
    base = dict(parser["bumpversion"])
    base["commit"] = "False"
    base["tag"] = "False"
    base["parse"] = DEV_PARSE
    base["serialize"] = "\n\t" + "\n\t".join(DEV_SERIALIZE)
    out["bumpversion"] = base
    for section in parser.sections():
        if section.startswith("bumpversion:part"):
            continue
        if section == "bumpversion":
            continue
        out[section] = dict(parser[section])
    with open(out_path, "w", encoding="utf-8", newline="\n") as handle:
        out.write(handle)
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subcommands = parser.add_subparsers(dest="command", required=True)

    subcommands.add_parser("kind", help="print the bump kind of the stdin commit records")
    planned = subcommands.add_parser("next", help="print the version the kind bumps to")
    planned.add_argument("--current-version", required=True)
    planned.add_argument("--kind", required=True, choices=["major", "minor", "patch"])
    dev = subcommands.add_parser("dev", help="print the PEP 440 dev version of the range")
    dev.add_argument("--current-version", required=True)
    dev.add_argument("--kind", required=True, choices=["major", "minor", "patch", "none"])
    dev.add_argument("--count", required=True, type=int)
    stamped = subcommands.add_parser("overlay", help="write a dev-stampable bump2version config")
    stamped.add_argument("--config", required=True)
    stamped.add_argument("--out", required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == "kind":
            print(classify(sys.stdin.read()))
        elif args.command == "next":
            print(next_version(args.current_version, args.kind))
        elif args.command == "dev":
            print(dev_version(args.current_version, args.kind, args.count))
        else:
            print(overlay(args.config, args.out))
    except ValueError as error:
        print(f"::error::{error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
