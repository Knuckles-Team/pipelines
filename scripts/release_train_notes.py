"""Release notes from conventional-commit records (PIPE-RELEASE-R034).

The stdin records are ``git log --format=%H%x1f%B%x00`` output -- the same feed
``release_train_version.py kind`` reads. The script groups the commits of one cut and
prints markdown: Breaking Changes, Features, Bug Fixes, then Everything else. Every line
carries the short SHA, so a reader can find the commit from the notes alone. A record with
no subject contributes nothing, and merge records are skipped: a squashed main has none,
and a merge that appears here would only repeat the commits below it.

    release_train_notes.py --version 3.4.0 [--last-tag v3.3.5] [--output notes.md]

``--last-tag`` names the range the notes cover in the header; ``--output`` writes the file
instead of stdout. The exit code is 0 for any input, including an empty range: a cut with
nothing to announce still produces a valid notes file.
"""

from __future__ import annotations

import argparse
import sys

from release_train_version import SUBJECT, records

FIX_TYPES = {"fix", "perf"}
GROUPS = (
    ("Breaking Changes", "breaking"),
    ("Features", "feat"),
    ("Bug Fixes", "fix"),
    ("Everything else", "other"),
)


def _kind(subject: str) -> str:
    """The notes group of one commit subject: breaking, feat, fix, or other."""
    match = SUBJECT.match(subject)
    if match and match["breaking"] == "!":
        return "breaking"
    commit_type = match["type"].lower() if match else ""
    if commit_type == "feat":
        return "feat"
    if commit_type in FIX_TYPES:
        return "fix"
    return "other"


def group(text: str) -> dict[str, list[tuple[str, str]]]:
    """Group (short sha, subject) pairs by notes group, preserving commit order."""
    grouped: dict[str, list[tuple[str, str]]] = {key: [] for _, key in GROUPS}
    for sha, message in records(text):
        lines = message.splitlines()
        subject = lines[0].strip() if lines else ""
        if not subject or subject.startswith("Merge"):
            continue
        if any(marker in message for marker in ("BREAKING CHANGE:", "BREAKING-CHANGE:")):
            key = "breaking"
        else:
            key = _kind(subject)
        grouped[key].append((sha[:12], subject))
    return grouped


def render(version: str, last_tag: str, text: str) -> str:
    """The markdown notes of one cut: a header, then one section per non-empty group."""
    grouped = group(text)
    lines = [f"## Release {version}", ""]
    if last_tag:
        lines += [f"Unreleased conventional commits since `{last_tag}`.", ""]
    announced = False
    for title, key in GROUPS:
        entries = grouped[key]
        if not entries:
            continue
        announced = True
        lines += [f"### {title}", ""]
        lines += [f"- {subject} ({sha})" for sha, subject in entries]
        lines.append("")
    if not announced:
        lines += ["_No conventional commits in this range._", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", required=True, help="the version the notes announce")
    parser.add_argument("--last-tag", default="", help="the tag the released range starts after")
    parser.add_argument("--output", default="", help="write the notes here instead of stdout")
    args = parser.parse_args(argv)
    notes = render(args.version, args.last_tag, sys.stdin.read())
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(notes)
    else:
        print(notes, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
