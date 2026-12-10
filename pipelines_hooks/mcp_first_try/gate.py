"""``mcp-first-try``: a release is refused unless the measured first-try rate holds (PIPE-GATES-R107).

The release configuration ``.config/mcp-first-try.toml`` of the product repository
holds ``profile`` (start ``reference``), ``threshold`` (start 0.90) and
``min_tasks``; a key beyond the three, or a threshold outside 0 to 1, exits 2.
The hook reads the report of the contract ``contracts/mcp-first-try-report.md``,
refuses a report whose profile differs from the declared one, refuses an overall
rate below the threshold, refuses a regression against the previous release
(``previous_report``), refuses a report the recorded transcripts do not replay
to (``replay_matches``, no model needed) and drives the run state machine
(``pipelines_hooks.mcp_first_try.machine``). A release without the report asset
fails with ``EVAL_REPORT_MISSING``.

Exit 0 clean, 1 refusals, 2 the gate could not run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from pipelines_hooks.core.errors import CannotRun, Unavailable
from pipelines_hooks.mcp_first_try.machine import IllegalTransition, transition

#: The report file name, also the release asset name (PIPE-GATES-R107.3).
REPORT_ASSET = "mcp-first-try-report.json"
#: The declared configuration of the product repository.
CONFIG_FILE = ".config/mcp-first-try.toml"
#: The declared keys, and no other (PIPE-GATES-R107.1).
CONFIG_KEYS = ("profile", "threshold", "min_tasks")
#: The published console script that re-scores a recorded transcript directory.
PAGE_SIZE = 100
REPLAY_COMMAND = ("arbora-evals", "replay")
API = "https://api.github.com"
TIMEOUT_SECONDS = 30
_EPS = 1e-9

Fetch = Callable[..., bytes]
Run = Callable[[Sequence[str]], tuple[int, str]]


class Refusal(NamedTuple):
    """One typed refusal: its code and the field or family that failed."""

    code: str
    detail: str


class PreviousRelease(NamedTuple):
    """The previous release's tag and its first-try report."""

    tag: str
    report: dict


@dataclass(frozen=True)
class Verdict:
    """The gate's verdict: its refusals and the baseline it measured against."""

    refusals: tuple[Refusal, ...]
    baseline: str | None

    @property
    def passed(self) -> bool:
        return not self.refusals


def load_config(path: Path) -> dict:
    """The declared configuration; a missing file, an unknown key or a bad value exits 2."""
    if not path.is_file():
        raise CannotRun(f"declare the first-try gate in {CONFIG_FILE} (profile, threshold, min_tasks)")
    try:
        config = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeError) as exc:
        raise CannotRun(f"{CONFIG_FILE} cannot be read: {exc}") from exc
    unknown = sorted(set(config) - set(CONFIG_KEYS))
    if unknown:
        raise CannotRun(
            f"{CONFIG_FILE}: unknown key(s) {', '.join(unknown)}; the gate declares only {', '.join(CONFIG_KEYS)}"
        )
    profile = config.get("profile")
    threshold = config.get("threshold")
    min_tasks = config.get("min_tasks")
    if not isinstance(profile, str) or not profile:
        raise CannotRun(f"{CONFIG_FILE}: profile must be a non-empty name")
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        raise CannotRun(f"{CONFIG_FILE}: threshold must be a number from 0 to 1")
    if isinstance(min_tasks, bool) or not isinstance(min_tasks, int) or min_tasks < 1:
        raise CannotRun(f"{CONFIG_FILE}: min_tasks must be an integer of at least 1")
    return {"profile": profile, "threshold": float(threshold), "min_tasks": min_tasks}


def _triple(mapping: object, key: str) -> dict:
    value = mapping.get(key) if isinstance(mapping, dict) else None
    return value if isinstance(value, dict) else {}


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _regressions(report: dict, previous: PreviousRelease) -> list[Refusal]:
    """Overall and family regressions against the previous release, each naming family, rates and tags."""
    out: list[Refusal] = []
    rate = _number(_triple(report, "overall").get("rate"))
    prev_rate = _number(_triple(previous.report, "overall").get("rate"))
    if rate is not None and prev_rate is not None and rate < prev_rate:
        out.append(
            Refusal(
                "EVAL_REGRESSION",
                f"overall rate {rate} fell below the previous release {previous.tag} rate {prev_rate}",
            )
        )
    current, earlier = report.get("families"), previous.report.get("families")
    if isinstance(current, dict) and isinstance(earlier, dict):
        for family in sorted(set(current) & set(earlier)):
            now, was = _triple(current, family), _triple(earlier, family)
            now_rate, was_rate = _number(now.get("rate")), _number(was.get("rate"))
            if now_rate is None or was_rate is None or was_rate - now_rate <= 0:
                continue
            raw_tasks = now.get("tasks")
            tasks = raw_tasks if isinstance(raw_tasks, int) and not isinstance(raw_tasks, bool) else 0
            if (was_rate - now_rate) * tasks > 1 + _EPS:
                out.append(
                    Refusal(
                        "EVAL_REGRESSION",
                        f"family {family} rate {now_rate} fell more than one task below the previous "
                        f"release {previous.tag} rate {was_rate}",
                    )
                )
    return out


def verdict(report: dict, config: dict, previous: PreviousRelease | None) -> Verdict:
    """The pure verdict: profile, coverage, threshold, regression; ``previous`` None is a first release."""
    refusals: list[Refusal] = []
    profile = report.get("profile")
    if profile != config["profile"]:
        refusals.append(
            Refusal("EVAL_PROFILE_MISMATCH", f"profile {profile!r} differs from the declared {config['profile']!r}")
        )
    overall = _triple(report, "overall")
    tasks = overall.get("tasks") if isinstance(overall.get("tasks"), int) else 0
    if tasks < config["min_tasks"]:
        refusals.append(
            Refusal(
                "EVAL_COVERAGE_INCOMPLETE",
                f"the report holds {tasks} task(s), fewer than the declared min_tasks {config['min_tasks']}",
            )
        )
    families = report.get("families")
    if isinstance(families, dict):
        refusals += [
            Refusal("EVAL_COVERAGE_INCOMPLETE", f"family {family} holds no task")
            for family in sorted(families)
            if not (_triple(families, family).get("tasks") or 0) >= 1
        ]
    rate = _number(overall.get("rate"))
    if rate is None or rate < config["threshold"]:
        refusals.append(
            Refusal(
                "EVAL_BELOW_THRESHOLD",
                f"overall rate {overall.get('rate')} is below the declared threshold {config['threshold']}",
            )
        )
    if previous is not None:
        refusals += _regressions(report, previous)
    return Verdict(tuple(refusals), previous.tag if previous else None)


def _api_get(url: str, accept: str = "application/vnd.github+json") -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "mcp-first-try", "Accept": accept})  # noqa: S310
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith(f"{API}/"):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
        return response.read()


def _releases(repo: str, fetch: Fetch) -> Iterator[dict]:
    """Every release of ``repo``, newest first, read one page at a time until a page is empty."""
    page = 1
    while True:
        try:
            batch = json.loads(fetch(f"{API}/repos/{repo}/releases?per_page={PAGE_SIZE}&page={page}").decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise CannotRun(f"the release API cannot read {repo}: HTTP {exc.code}") from exc
        except (OSError, urllib.error.URLError, ValueError) as exc:
            raise CannotRun(f"the release API cannot read {repo}: {exc}") from exc
        if not isinstance(batch, list):
            raise CannotRun(f"the release API returned no release list for {repo}")
        if not batch:
            return
        yield from sorted(batch, key=lambda r: str(r.get("created_at") or ""), reverse=True)
        if len(batch) < PAGE_SIZE:
            return
        page += 1


def previous_report(repo: str, *, fetch: Fetch = _api_get) -> PreviousRelease | None:
    """The latest release of ``repo`` that carries the report asset; None when no release carries one."""
    for release in _releases(repo, fetch):
        for asset in release.get("assets") or []:
            if not isinstance(asset, dict) or asset.get("name") != REPORT_ASSET:
                continue
            try:
                body = json.loads(fetch(str(asset["url"]), "application/octet-stream").decode("utf-8"))
            except (OSError, urllib.error.URLError, ValueError, KeyError) as exc:
                raise CannotRun(
                    f"the release asset {REPORT_ASSET} of {release.get('tag_name')} cannot be read: {exc}"
                ) from exc
            if not isinstance(body, dict):
                raise CannotRun(f"the release asset {REPORT_ASSET} of {release.get('tag_name')} is not a report")
            return PreviousRelease(tag=str(release.get("tag_name") or ""), report=body)
    return None


def _run_replay(argv: Sequence[str]) -> tuple[int, str]:
    proc = subprocess.run(list(argv), capture_output=True, text=True, check=False)
    if proc.returncode and proc.returncode != 127:
        return proc.returncode, proc.stdout + proc.stderr
    return proc.returncode, proc.stdout


def _first_difference(left: object, right: object, path: str) -> str | None:
    if left == right:
        return None
    if isinstance(left, dict) and isinstance(right, dict):
        for key in sorted({*left, *right}, key=str):
            child = key if not path else f"{path}.{key}"
            found = _first_difference(left.get(key), right.get(key), child)
            if found is not None:
                return found
        return path or "<document>"
    return path or "<document>"


def replay_matches(report_text: str, transcripts: Path, *, run: Run | None = None) -> str | None:
    """Re-score the recorded transcripts and compare with the report byte for byte.

    None when the replay equals the report; else the first differing key. The
    replay needs no model endpoint and no sandbox (PIPE-GATES-R107.5).
    """
    try:
        code, replayed = (run or _run_replay)([*REPLAY_COMMAND, str(transcripts)])
    except FileNotFoundError as exc:
        raise Unavailable(
            "arbora-evals is not installed", remedy="install the repository that publishes arbora-evals"
        ) from exc
    if code != 0:
        raise CannotRun(f"arbora-evals replay failed on {transcripts}: {replayed.strip()[-400:]}")
    if replayed == report_text:
        return None
    try:
        return _first_difference(json.loads(report_text), json.loads(replayed), "") or "<document>"
    except ValueError:
        return "<document>"


def transcript_digest(transcripts: Path) -> str:
    """One sha256 over the sorted transcript directory: every relative path and its bytes."""
    digest = hashlib.sha256()
    for path in sorted(p for p in transcripts.rglob("*") if p.is_file()):
        digest.update(path.relative_to(transcripts).as_posix().encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _remote_repo(root: Path) -> str | None:
    """The ``owner/repository`` of the checkout's origin, when it is a public GitHub remote."""
    proc = subprocess.run(
        ["git", "-C", str(root), "config", "--get", "remote.origin.url"], capture_output=True, text=True, check=False
    )
    url = proc.stdout.strip()
    if url.startswith("https://github.com/") or url.startswith("git@github.com:"):
        path = url.removeprefix("https://github.com/").removeprefix("git@github.com:").removesuffix(".git")
        if path.count("/") == 1:
            return path
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mcp-first-try", description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="the product repository")
    parser.add_argument("--report", default=REPORT_ASSET, help="the first-try report, relative to the root")
    parser.add_argument("--config", default=CONFIG_FILE, help="the declared configuration, relative to the root")
    parser.add_argument("--transcripts", default="mcp-first-try-transcripts", help="the recorded transcript directory")
    parser.add_argument("--repo", help="owner/repository of the release API; default: the checkout's origin")
    parser.add_argument("--digest-out", type=Path, help="write the transcript digest and the verdict here")
    args = parser.parse_args(argv)
    root = args.root
    try:
        config = load_config(root / args.config)
    except CannotRun as exc:
        print(f"mcp-first-try: CANNOT RUN: {exc}", file=sys.stderr)
        return 2
    report_path = root / args.report
    if not report_path.is_file():
        print(f"EVAL_REPORT_MISSING {report_path}: the release produced no first-try report", file=sys.stderr)
        return 1
    try:
        report_text = report_path.read_text(encoding="utf-8")
        report = json.loads(report_text)
    except (OSError, ValueError, UnicodeError) as exc:
        print(f"mcp-first-try: CANNOT RUN: the report cannot be read: {exc}", file=sys.stderr)
        return 2
    repo = args.repo or _remote_repo(root)
    if not repo:
        print("mcp-first-try: CANNOT RUN: name the repository with --repo owner/repository", file=sys.stderr)
        return 2
    try:
        previous = previous_report(repo)
    except CannotRun as exc:
        print(f"mcp-first-try: CANNOT RUN: {exc}", file=sys.stderr)
        return 2
    refusals: list[Refusal] = []
    transcripts = root / args.transcripts
    if transcripts.is_dir():
        differing = replay_matches(report_text, transcripts)
        if differing is not None:
            refusals.append(
                Refusal(
                    "EVAL_REPORT_UNREPRODUCIBLE",
                    f"the recorded transcripts re-score to a different report at {differing}",
                )
            )
    else:
        refusals.append(
            Refusal("EVAL_REPORT_UNREPRODUCIBLE", f"the recorded transcript directory {transcripts} is absent")
        )
    decision = verdict(report, config, previous)
    refusals += list(decision.refusals)
    event = "pass" if decision.passed else "refuse"
    state = report.get("state") if isinstance(report.get("state"), str) else ""
    try:
        transition(state, event)
    except IllegalTransition as exc:
        refusals.append(Refusal(exc.code, f"the report state {state!r} cannot take the {event!r} edge"))
    for refusal in refusals:
        print(f"{refusal.code} {refusal.detail}", file=sys.stderr)
    if args.digest_out is not None:
        digest = transcript_digest(transcripts) if transcripts.is_dir() else ""
        args.digest_out.write_text(
            json.dumps(
                {
                    "report": args.report,
                    "transcripts": args.transcripts,
                    "transcripts_digest": digest,
                    "repo": repo,
                    "state": state,
                    "baseline": decision.baseline,
                    "passed": not refusals,
                },
                indent=1,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
    if refusals:
        print(f"mcp-first-try: REFUSED: {len(refusals)} refusal(s)", file=sys.stderr)
        return 1
    print(f"mcp-first-try: passed (baseline {decision.baseline or 'none'})")
    return 0
