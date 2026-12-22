"""A job that a pull request can start and that runs the tree's code holds no secret (PIPE-GATES-R060).

A pull request changes the code that such a job runs, so that code could read the secret. A job that needs a
secret reads the tree as data and starts nothing from it. ``GITHUB_TOKEN`` is not counted: the job's
``permissions`` bound it. ``secrets.NAME != ''`` is not counted: it hands on a yes or no, not the value.
"""

from __future__ import annotations

import re

import yaml

SECRET = re.compile(r"secrets\.(?!GITHUB_TOKEN\b)(\w+)(?!\w|\s*!=\s*'')")
#: Events that a pull request, or a caller running on one, can start.
OPEN_EVENTS = {"pull_request", "pull_request_target", "workflow_call"}
#: A job condition that a pull request never meets.
CLOSED_IF = re.compile(
    r"github\.event_name\s*!=\s*'pull_request'|github\.event_name\s*==\s*'(?:push|schedule|workflow_dispatch)'"
    r"|startsWith\(\s*github\.ref\s*,[^)]*refs/tags/"
)
TREE_CODE = re.compile(
    r"\bbash -c \"\$|\buv (?:sync|run)\b|\b(?:npm|pnpm|yarn|bun) (?:ci|run|test|install(?! --global))\b|\bpytest\b"
    r"|\bpre-commit (?:run|install)|\bcargo (?:build|test|run|nextest|check|clippy)\b|\bmake \w|\bpip install (?:-e )?\."
    r"|\bpipelines-hook\b|\bbash (?:\./)?scripts/|\bpython3? (?:-\w+ )*scripts/|(?:^|\s)\./[\w-]"
)


def scan_text(rel: str, text: str) -> list[str]:
    """One finding for each job that holds a secret beside code of the tree."""
    document = yaml.safe_load(text)
    if not isinstance(document, dict):
        return []
    # YAML reads the key ``on`` as true.
    events = document.get("on", document.get(True)) or ()
    if not OPEN_EVENTS & ({events} if isinstance(events, str) else set(events)):
        return []
    shared = str(document.get("env") or "")
    findings = []
    for name, job in (document.get("jobs") or {}).items():
        steps = job.get("steps") if isinstance(job, dict) else None
        if not steps or CLOSED_IF.search(str(job.get("if", ""))):
            continue
        held = sorted(set(SECRET.findall(shared + str(job.get("env") or "") + "".join(map(str, steps)))))
        runs = [step for step in steps if TREE_CODE.search(str(step.get("run", "")))]
        if held and runs:
            findings.append(
                f"{rel}: job {name!r} holds {', '.join(held)} and runs code of the tree in step "
                f"{runs[0].get('name', '?')!r}: move the secret to a job that only reads the tree"
            )
    return findings
