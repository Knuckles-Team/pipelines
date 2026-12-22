"""Create the GitHub release of an already published version when it is missing (PIPE-RELEASE-R018.10)."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
import tomllib
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

_SOURCE = Path(__file__).resolve().parents[1] / "verify-release-source" / "verify_release_source.py"
_spec = importlib.util.spec_from_file_location("verify_release_source", _SOURCE)
api = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(api)


def create(prefix: str, document: dict, environment: dict) -> bool:
    """Post the release; ``False`` when GitHub refuses it as invalid, for example because it exists."""
    request = Request(
        environment["RELEASE_API_URL"].rstrip("/") + prefix + "/releases",
        data=json.dumps(document).encode(),
        headers={
            "Authorization": f"Bearer {environment['RELEASE_TOKEN']}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        method="POST",
    )
    try:
        with build_opener(api.NoRedirect()).open(request, timeout=15) as response:
            response.read(1024)
    except HTTPError as error:
        if error.code == 422:
            return False
        raise ValueError(f"GitHub refused the release (HTTP {error.code})") from error
    return True


def complete(environment: dict, root: Path) -> str:
    """Create the release of the tag unless it exists; answer what happened."""
    tag = environment.get("RELEASE_TAG", "")
    api.require(re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag) is not None, "the tag is no release version")
    repository = environment.get("RELEASE_REPOSITORY", "")
    api.require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) is not None, "invalid release repository")
    commit = api.commit_sha(environment.get("EXPECTED_COMMIT"))
    prefix = "/repos/" + repository
    api.api_get(prefix, environment)  # a 404 of an unreadable repository is no absent release
    release = f"{prefix}/releases/tags/{tag}"
    if api.api_get(release, environment, missing=True) is not None:
        return f"The GitHub release {tag} exists"
    reference = api.api_get(f"{prefix}/git/ref/tags/{tag}", environment, missing=True)
    api.require(reference is not None, "the release tag does not exist")
    api.require(api.tag_commit(reference, prefix, environment) == commit, "the release tag is on another commit")
    name = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["name"]
    version = tag.removeprefix("v")
    body = (
        f"PyPI: [`{name}` {version}](https://pypi.org/project/{name}/{version}/)\n\n"
        f'```bash\npip install "{name}=={version}"\n```\n\nCommit: {commit}\n'
    )
    document = {"tag_name": tag, "name": f"Release {tag}", "body": body, "make_latest": "legacy"}
    if not create(prefix, document, environment):
        api.require(
            api.api_get(release, environment, missing=True) is not None, "GitHub refused the release (HTTP 422)"
        )
        return f"The GitHub release {tag} exists"
    return f"Created the missing GitHub release {tag}"


def main() -> int:
    try:
        print(f"::notice::{complete(dict(os.environ), Path.cwd())}")
    except (ValueError, OSError, KeyError, URLError) as error:
        print(f"::error::GitHub release incomplete: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
