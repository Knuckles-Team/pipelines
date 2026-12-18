"""release-publish: upload exactly the files a passing candidate evidence file lists, with a token that lives in memory.

This is the publish step of the local release path (PIPE-RELEASE-R029.5). It runs inside a cluster Job whose
service account is the only identity allowed to read the index token; it is never run from a developer host.

    1. every file in the candidate directory is checked against the passing evidence (``release-candidate``): a file
       the evidence does not list, a changed byte, a failed check or leg, or a missing required platform refuses the
       whole publication before any credential is touched;
    2. the Job logs in to OpenBao with its own service account token (kubernetes auth, a role bound to that service
       account and namespace), reads one key, and revokes the short-lived OpenBao token as soon as it has it;
    3. the files are uploaded in-process through twine's library; the token is a local variable that is never put in
       an environment variable, a command line, a file, a log line or an exception message.

``--dry-run`` (``rehearse``) does steps 1 and 3 against a stand-in index, with a placeholder token, and never contacts
OpenBao or the release record. A real publication moves the release record (``lifecycle.py``) from ``signed_off`` to
``published`` only after every file is uploaded.

    pipelines-hook release-publish --evidence E --dir D (--dry-run --commit SHA --index-url STAND_IN | --record R --bao-address URL)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

from pipelines_hooks.release import candidate, lifecycle

SERVICE_ACCOUNT_TOKEN = Path("/var/run/secrets/kubernetes.io/serviceaccount/token")
DEFAULT_INDEX = "https://upload.pypi.org/legacy/"
UPLOADABLE = (".whl", ".tar.gz")


class PublishError(RuntimeError):
    """A refusal; the message never carries a credential."""


def uploadable(directory: Path) -> list[Path]:
    return sorted(p for p in directory.iterdir() if p.is_file() and p.name.endswith(UPLOADABLE))


def _bao(address: str, path: str, token: str | None = None, body: dict | None = None) -> dict:
    request = urllib.request.Request(
        f"{address}/v1/{path}",
        data=None if body is None else json.dumps(body).encode(),
        method="GET" if body is None else "POST",
        headers={"X-Vault-Token": token} if token else {},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310 - the address is operator configuration
            return json.loads(response.read() or b"{}")
    except Exception as error:  # report the class only: a response body may echo a credential
        raise PublishError(f"OpenBao {path.split('/')[0]} request failed ({type(error).__name__})") from None


def fetch_token(address: str, role: str, path: str, key: str, jwt_file: Path = SERVICE_ACCOUNT_TOKEN) -> str:
    """The index token, read with a login that is revoked right after the read."""
    try:
        jwt = jwt_file.read_text(encoding="utf-8").strip()
    except OSError:
        raise PublishError("no service account token: this step only runs in its cluster Job") from None
    login = _bao(address, "auth/kubernetes/login", body={"role": role, "jwt": jwt})
    session = (login.get("auth") or {}).get("client_token")
    if not session:
        raise PublishError("OpenBao login returned no token")
    try:
        value = ((_bao(address, f"apps/data/{path}", token=session).get("data") or {}).get("data") or {}).get(key)
    finally:
        try:
            _bao(address, "auth/token/revoke-self", token=session, body={})
        except PublishError:
            print("release-publish: the OpenBao session token was not revoked; it expires on its own", file=sys.stderr)
    if not isinstance(value, str) or not value:
        raise PublishError("the index token path holds no usable key")
    return value


def check_access(address: str, role: str, path: str, jwt_file: Path = SERVICE_ACCOUNT_TOKEN) -> dict[str, list[str]]:
    """What the Job's login may do, without reading any value: the capabilities on the token path and a path it must not touch."""
    try:
        jwt = jwt_file.read_text(encoding="utf-8").strip()
    except OSError:
        raise PublishError("no service account token: this step only runs in its cluster Job") from None
    session = ((_bao(address, "auth/kubernetes/login", body={"role": role, "jwt": jwt})).get("auth") or {}).get(
        "client_token"
    )
    if not session:
        raise PublishError("OpenBao login returned no token")
    try:
        answer: dict[str, list[str]] = {}
        for checked in (f"apps/data/{path}", "apps/data/npm", "apps/data/ci/other", "sys/policies/acl"):
            reply = _bao(address, "sys/capabilities-self", token=session, body={"paths": [checked]})
            answer[checked] = list(reply.get("capabilities") or reply.get(checked) or [])
    finally:
        _bao(address, "auth/token/revoke-self", token=session, body={})
    return answer


def upload(files: list[Path], index_url: str, token: str) -> None:
    """Upload through twine's library; the credential goes into its settings object and nowhere else."""
    from twine import settings
    from twine.commands import upload as twine_upload

    twine_settings = settings.Settings(
        username="__token__",
        password=token,
        repository_url=index_url,
        non_interactive=True,
        # twine supports skipping a file the index already serves only for PyPI itself
        skip_existing=index_url.startswith("https://upload.pypi.org/"),
    )
    try:
        twine_upload.upload(twine_settings, [str(f) for f in files])
    except Exception as error:  # twine messages can quote a response; keep only the class
        raise PublishError(f"upload failed ({type(error).__name__})") from None


def rehearse(evidence: Path, commit: str | dict[str, str], directory: Path, index_url: str) -> list[str]:
    """A dry run: the same check, then the files go to a stand-in index with a placeholder credential."""
    files = uploadable(directory)
    problems = candidate.check(evidence, commit, files)
    if problems:
        raise PublishError("REFUSED: " + "; ".join(problems))
    listed = len(json.loads(evidence.read_text(encoding="utf-8"))["manifest"])
    if listed != len(files):
        raise PublishError(f"REFUSED: the evidence lists {listed} file(s) and the directory holds {len(files)}")
    upload(files, index_url, "dry-run")
    return [f.name for f in files]


def _publish_recorded(args: argparse.Namespace, bao: dict) -> list[str]:
    """One publication of a signed-off record: the state machine decides, then the files go, then the record moves.

    The ``publish`` event is guarded on the record being ``signed_off`` and every file being the tested bytes of the
    record's commit, so a refusal here leaves nothing uploaded and no credential requested; a refusal that names the
    bytes or the platforms also moves the record to ``refused``. A failed upload leaves it ``signed_off`` to be re-run.
    """
    record = lifecycle.load(args.record)
    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    files = uploadable(args.directory)
    try:
        after = lifecycle.advance(record, "publish", evidence=evidence, files=files)
    except lifecycle.Refusal as refusal:
        if record["state"] == "signed_off" and refusal.code != "ILLEGAL_TRANSITION":
            lifecycle.save(args.record, lifecycle.advance(record, "refuse", reason=str(refusal)))
        raise
    listed = len(evidence["manifest"])
    if listed != len(files):
        raise PublishError(f"the evidence lists {listed} file(s) and the directory holds {len(files)}")
    token = fetch_token(bao["address"], bao["role"], bao["path"], bao["key"])
    upload(files, args.index_url, token)
    lifecycle.save(args.record, after)
    return [f.name for f in files]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--commit", action="append", default=[], help="a dry run only: a sha, or name=sha per package")
    parser.add_argument("--dir", type=Path, required=True, dest="directory")
    parser.add_argument("--index-url", default=DEFAULT_INDEX)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--check-access", action="store_true", help="log in, print what the role may do, read no value")
    parser.add_argument(
        "--bao-address", default=os.environ.get("BAO_ADDR", ""), help="OpenBao address; the Job passes it"
    )
    parser.add_argument("--record", type=Path, help="the release record (lifecycle.py); required unless --dry-run")
    parser.add_argument("--bao-role", default="release-publish")
    parser.add_argument("--bao-path", default="ci/pypi")
    parser.add_argument("--bao-key", default="PYPI_API_TOKEN")
    args = parser.parse_args(argv)
    if args.check_access:
        try:
            for path, caps in check_access(args.bao_address.rstrip("/"), args.bao_role, args.bao_path).items():
                print(f"release-publish: {path}: {','.join(caps) or 'deny'}")
        except PublishError as error:
            print(f"release-publish: REFUSED {error}")
            return 1
        return 0
    if args.dry_run and args.index_url == DEFAULT_INDEX:
        print(
            "release-publish: a dry run needs an explicit stand-in --index-url, never the real index", file=sys.stderr
        )
        return 2
    bao = {"address": args.bao_address.rstrip("/"), "role": args.bao_role, "path": args.bao_path, "key": args.bao_key}
    if not args.dry_run and (not args.record or not args.bao_address):
        print("release-publish: a real publication needs --record and --bao-address", file=sys.stderr)
        return 2
    try:
        sent = (
            rehearse(args.evidence, candidate.parse_commits(args.commit), args.directory, args.index_url)
            if args.dry_run
            else _publish_recorded(args, bao)
        )
    except (PublishError, lifecycle.Refusal) as error:
        print(f"release-publish: REFUSED {error}")
        return 1
    print(f"release-publish: {'dry run: ' if args.dry_run else ''}{len(sent)} file(s) uploaded: {', '.join(sent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
