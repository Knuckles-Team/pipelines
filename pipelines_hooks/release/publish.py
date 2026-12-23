"""release-publish: publish one signed-off candidate set, byte for byte, and build nothing (PIPE-RELEASE-R029.7).

    pipelines-hook release-publish record   --set DIR --smoke smoke.json --out evidence.json [--follows FILE=DATE]
    pipelines-hook release-publish sign-off --set DIR --evidence evidence.json --by NAME [--note TEXT]
    pipelines-hook release-publish run      --set DIR --evidence evidence.json [--execute]

The candidate set is one directory. ``SHA256SUMS`` lists every other file in it, and the SHA-256 of ``SHA256SUMS``
is the digest of the set. ``candidate.json`` names the commit and the version, and optionally the server image, the
GitHub release, the start proofs of the native build jobs, the symbol file of each platform wheel and the files that
follow later for the same version. A platform wheel without its symbol file refuses the set.
``record`` accepts such a set only when each of these files is also named by hand, with its date. The evidence names the digest of the set, the smoke result and the sign-off.

``run`` contacts nothing until the evidence vouches for this exact set. It then reads the state of every part and
prints each step as "already done" or "would do". With ``--execute`` it does the open steps in one fixed order: the
package index, the images and their tags, the GitHub release. The index comes first because it never replaces a file. Every
step reads its result back, and a repeated run continues where the last one stopped.

Credentials come from the environment (``PYPI_API_TOKEN``, ``DOCKER_USERNAME`` and ``DOCKER_PASSWORD``,
``GH_TOKEN``) and appear in no command line and no output. Exit 0 when every step is done or planned, 1 for a
refusal with its code, 2 when the command cannot run.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from packaging.utils import InvalidSdistFilename, InvalidWheelFilename, parse_sdist_filename, parse_wheel_filename
from packaging.version import InvalidVersion, Version

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.release.image_archive import ImageArchive, load_archive

SUMS, CANDIDATE, SCHEMA = "SHA256SUMS", "candidate.json", "release-evidence/1"
START_STEPS = ["start", "write", "kill", "start", "read"]
HEX, DIGEST, COMMIT = r"[0-9a-f]{64}", re.compile(r"sha256:[0-9a-f]{64}"), re.compile(r"[0-9a-f]{40}")
UPLOADER = Path(__file__).with_name("twine-requirements.txt")
INDEX_TYPES = "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json"


#: The files that hold no program. A file of another kind refuses the set, so nothing slips past the start proof.
#: The programs in the image archive are its platforms, and each of them needs a proof of its own.
ARCHIVE = ".oci.tar"
SYMBOLS = ".tar.zst"
KINDS = {".tar.gz": "source archive", ".json": "metadata", ARCHIVE: "image archive", SYMBOLS: "symbol file"}


class Refused(Exception):
    """A refusal with its code; nothing after it runs."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code


@dataclass(frozen=True)
class Endpoints:
    """The public services, and how long the index may take to serve an upload."""

    index: str = "https://pypi.org/pypi"
    upload: str = "https://upload.pypi.org/legacy/"
    github: str = "https://api.github.com"
    patience: float = 600.0
    pause: float = 10.0


ENDPOINTS = Endpoints()


@dataclass(frozen=True)
class CandidateSet:
    """The checked content of one candidate directory."""

    directory: Path
    digest: str
    files: Mapping[str, str]
    commit: str
    version: str
    latest: bool
    images: Mapping[str, Any] | None
    github: Mapping[str, str] | None
    starts: Mapping[str, str]
    follows: Mapping[str, Mapping[str, str]]
    archive: ImageArchive | None = None

    def packages(self) -> list[str]:
        """The files for the index: wheels first, so that an installer never meets the source archive alone."""
        wheels = sorted(name for name in self.files if name.endswith(".whl"))
        return wheels + sorted(name for name in self.files if name.endswith(".tar.gz"))

    def digests(self) -> dict[str, str]:
        """Everything a smoke can test: name to digest."""
        found = {name: "sha256:" + self.files[name] for name in self.packages()}
        if self.images:
            found |= {"image index": self.images["index"], **self.images["platforms"]}
        return found

    def programs(self) -> list[str]:
        """What has to start before it is published: every wheel and every platform of the image."""
        wheels = [name for name in self.packages() if name.endswith(".whl")]
        return wheels + sorted(self.images["platforms"] if self.images else [])


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def _json_object(path: Path, code: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as error:
        raise Refused(code, f"{path.name} is not readable JSON ({type(error).__name__})") from None
    if not isinstance(value, dict):
        raise Refused(code, f"{path.name} is not a JSON object")
    return value


def _require(condition: object, code: str, detail: str) -> None:
    if not condition:
        raise Refused(code, detail)


def _keys(value: object, required: set[str], optional: set[str] = frozenset()) -> bool:  # type: ignore[assignment]
    return isinstance(value, dict) and required <= value.keys() <= required | optional


def _text(value: object) -> bool:
    return isinstance(value, str) and bool(value)


def load_set(directory: Path) -> CandidateSet:
    """Read a candidate directory; every file must be listed with its digest and nothing may be missing."""
    code = "CANDIDATE_SET_INVALID"
    if not directory.is_dir():
        raise CannotRun(f"release-publish: {directory} is no directory")
    entries = {path.name: path for path in directory.iterdir()}
    strange = sorted(name for name, path in entries.items() if path.is_symlink() or not path.is_file())
    _require(not strange, code, f"not a plain file: {', '.join(strange)}")
    _require(SUMS in entries and CANDIDATE in entries, code, f"{SUMS} and {CANDIDATE} are required")
    sums = entries.pop(SUMS).read_bytes()
    listed: dict[str, str] = {}
    for line in sums.decode("utf-8", errors="replace").splitlines():
        match = re.fullmatch(rf"({HEX}) [ *]([^/\\]+)", line)
        _require(match and match[2] not in listed, code, f"{SUMS} holds an invalid or repeated line")
        assert match is not None
        listed[match[2]] = match[1]
    _require(listed.keys() == entries.keys(), code, f"{SUMS} and the directory name different files")
    for name, path in entries.items():
        _require(_sha256(path.read_bytes()) == listed[name], code, f"{name} differs from {SUMS}")

    data = _json_object(directory / CANDIDATE, code)
    _require(
        _keys(data, {"commit", "version", "latest"}, {"images", "github_release", "starts", "follows", "symbols"}),
        code,
        f"{CANDIDATE}: keys",
    )
    _require(
        COMMIT.fullmatch(str(data["commit"])) and _version(data["version"]), code, f"{CANDIDATE}: commit or version"
    )
    _require(isinstance(data["latest"], bool), code, f"{CANDIDATE}: latest")
    images, github = data.get("images"), data.get("github_release")
    if images is not None:
        _require(_keys(images, {"image", "file", "index", "platforms"}), code, f"{CANDIDATE}: images")
        platforms = images["platforms"]
        _require(isinstance(platforms, dict) and platforms, code, f"{CANDIDATE}: image platforms")
        _require(
            all(DIGEST.fullmatch(str(item)) for item in (images["index"], *platforms.values())),
            code,
            f"{CANDIDATE}: an image digest is invalid",
        )
        _require(_text(images["image"]), code, f"{CANDIDATE}: image name")
    archives = [name for name in listed if name.endswith(ARCHIVE)]
    _require(archives == ([images["file"]] if images else []), code, f"{CANDIDATE} names another image archive")
    if github is not None:
        _require(_keys(github, {"repository", "tag"}), code, f"{CANDIDATE}: github_release")
        _require(re.fullmatch(r"[\w.-]+/[\w.-]+", str(github["repository"])), code, f"{CANDIDATE}: repository")
        _require(_text(github["tag"]), code, f"{CANDIDATE}: release tag")
    found = CandidateSet(
        directory, _sha256(sums), listed, data["commit"], data["version"], data["latest"], images, github, {}, {}
    )
    _require(found.packages() or images, code, "the set holds no package and no image")
    for name in found.packages():
        _project(name)
    for name in listed:
        _kind(name)
    _check_symbols(data.get("symbols", []), found)
    archive = _archive(directory / images["file"], images) if images else None
    starts, follows = _starts(data.get("starts", []), found), _follows(data, found)
    return replace(found, starts=starts, follows=follows, archive=archive)


def _archive(path: Path, images: Mapping[str, Any]) -> ImageArchive:
    try:
        return load_archive(path, images["index"], images["platforms"])
    except ValueError as error:
        raise Refused("IMAGE_DIGEST_DIFFERS", f"{path.name}: {error}") from None


def _check_symbols(entries: object, candidate: CandidateSet) -> None:
    """Refuse a platform wheel without its symbol file: nobody could read a crash of that release."""
    code = "CANDIDATE_SET_INVALID"
    _require(isinstance(entries, list), code, f"{CANDIDATE}: symbols")
    assert isinstance(entries, list)
    named: dict[str, str] = {}
    for item in entries:
        shaped = _keys(item, {"name", "file", "build_id"}) and all(map(_text, item.values()))
        _require(shaped and item["name"] not in named, code, "an entry of symbols needs a name, a file and a build_id")
        _require(item["name"] in candidate.files, code, f"symbols names {item['name']}, which is not in the set")
        _require(item["build_id"] in item["file"], code, f"{item['file']} does not carry its build-id")
        named[item["name"]] = item["file"]
    held = {name for name in candidate.files if name.endswith(SYMBOLS)}
    native = {name for name in candidate.files if name.endswith(".whl") and not name.endswith("-any.whl")}
    if absent := sorted((native - named.keys()) | {name for name, file in named.items() if file not in held}):
        raise Refused("SYMBOLS_MISSING", f"no symbol file in the set for {', '.join(absent)}")
    _require(held == set(named.values()), code, f"{CANDIDATE} does not name every symbol file")


def _starts(proofs: object, candidate: CandidateSet) -> dict[str, str]:
    """Program name to the job that started it; a proof counts only for the exact digest in the set."""
    code = "CANDIDATE_SET_INVALID"
    _require(isinstance(proofs, list), code, f"{CANDIDATE}: starts")
    assert isinstance(proofs, list)
    known, found = candidate.digests(), {}
    for item in proofs:
        _require(_keys(item, {"name", "digest", "by", "steps"}) and _text(item["by"]), code, "a start proof is invalid")
        _require(item["steps"] == START_STEPS, code, f"the start proof of {item['name']} lacks a step")
        _require(known.get(item["name"]) == item["digest"], code, f"a start proof names other bytes: {item['name']}")
        found[item["name"]] = item["by"]
    return found


def _follows(data: Mapping[str, Any], candidate: CandidateSet) -> dict[str, dict[str, str]]:
    """The absent files that the set announces, each with a date and a reason."""
    code, items = "CANDIDATE_SET_INVALID", data.get("follows", [])
    _require(isinstance(items, list), code, f"{CANDIDATE}: follows")
    found: dict[str, dict[str, str]] = {}
    for item in items:
        shaped = _keys(item, {"name", "decided", "reason"}) and all(map(_text, item.values()))
        _require(shaped and _is_date(item["decided"]), code, "an entry of follows needs a name, a date and a reason")
        name = item["name"]
        _require(name not in candidate.files and name not in found, code, f"{name} is announced and present or twice")
        _require(_project(name)[1] == str(Version(candidate.version)), code, f"{name} is of another version")
        found[name] = item
    return found


def _version(text: object) -> bool:
    try:
        return _text(text) and bool(Version(str(text)))
    except InvalidVersion:
        return False


def _is_date(text: str) -> bool:
    try:
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def _kind(filename: str) -> str:
    """What a file is; a kind that is not known refuses the set."""
    known = next((kind for suffix, kind in {**KINDS, ".whl": "wheel"}.items() if filename.endswith(suffix)), None)
    if known is None:
        raise Refused("CANDIDATE_SET_INVALID", f"{filename} is of no known kind: {', '.join(['.whl', *KINDS])}")
    return known


def _project(filename: str) -> tuple[str, str]:
    """The normalized project name and the version that a distribution file belongs to."""
    try:
        parsed = parse_wheel_filename(filename) if filename.endswith(".whl") else parse_sdist_filename(filename)
    except (InvalidWheelFilename, InvalidSdistFilename):
        raise Refused("CANDIDATE_SET_INVALID", f"{filename} is no distribution file name") from None
    return str(parsed[0]), str(parsed[1])


# --- evidence ---------------------------------------------------------------------------------------------------


def check_smoke(smoke: object, candidate: CandidateSet) -> dict[str, Any]:
    """The smoke section in its one shape; what it tested must be in the set."""
    code = "EVIDENCE_INVALID"
    _require(_keys(smoke, {"passed", "finished_at", "checks", "tested"}), code, "smoke: keys")
    assert isinstance(smoke, dict)
    checks, tested = smoke["checks"], smoke["tested"]
    _require(isinstance(smoke["passed"], bool) and _text(smoke["finished_at"]), code, "smoke: passed or finished_at")
    _require(isinstance(checks, list) and checks and isinstance(tested, list) and tested, code, "smoke: empty lists")
    for item in checks:
        shaped = _keys(item, {"name", "passed"}, {"detail"}) and _text(item["name"])
        _require(shaped and isinstance(item["passed"], bool) and isinstance(item.get("detail", ""), str), code, "check")
    known = candidate.digests()
    for item in tested:
        _require(_keys(item, {"name", "digest"}), code, "smoke: tested")
        if known.get(item["name"]) != item["digest"]:
            raise Refused("TESTED_OTHER_BYTES", f"{item['name']} was tested with a digest that is not in the set")
    _require(smoke["passed"] == all(item["passed"] for item in checks), code, "passed contradicts the checks")
    return smoke


def approval(evidence: Mapping[str, Any]) -> str:
    """What a sign-off approves: the set, the commit, the smoke and what follows, as one digest."""
    return "sha256:" + _sha256(
        _canonical({key: evidence[key] for key in evidence if key not in ("schema", "sign_off")})
    )


def check_evidence(evidence: Mapping[str, Any], candidate: CandidateSet, *, signed: bool = True) -> None:
    """Refuse unless the evidence vouches for this exact set, with a passed smoke and a valid sign-off."""
    code = "EVIDENCE_INVALID"
    _require(_keys(evidence, {"schema", "candidate_set", "commit", "smoke"}, {"sign_off", "follows"}), code, "keys")
    _require(evidence["schema"] == SCHEMA, code, f"the schema is not {SCHEMA}")
    if (evidence["candidate_set"], evidence["commit"]) != (candidate.digest, candidate.commit):
        raise Refused("EVIDENCE_FOR_OTHER_SET", "the evidence names another candidate set")
    if not check_smoke(evidence["smoke"], candidate)["passed"]:
        raise Refused("SMOKE_FAILED", "the smoke of this set did not pass")
    check_follows(evidence.get("follows", {}), candidate)
    if not signed:
        return
    sign_off = evidence.get("sign_off")
    if sign_off is None:
        raise Refused("NOT_SIGNED_OFF", "nobody signed this evidence off")
    _require(
        _keys(sign_off, {"by", "at", "approves"}, {"note"}) and all(map(_text, sign_off.values())), code, "sign_off"
    )
    if sign_off["approves"] != approval(evidence):
        raise Refused("SIGN_OFF_STALE", "the evidence changed after the sign-off")


def check_follows(accepted: object, candidate: CandidateSet) -> None:
    """Refuse unless exactly the announced files were named by hand, each with its date."""
    announced = {name: item["decided"] for name, item in candidate.follows.items()}
    if accepted != announced:
        named = ", ".join(f"{name}={day}" for name, day in announced.items()) or "nothing"
        raise Refused("FOLLOWS_NOT_ACCEPTED", f"the set announces {named}; name exactly this with --follows")


def proofs(evidence: Mapping[str, Any], candidate: CandidateSet) -> dict[str, str]:
    """How each file and image was proven; a program that nothing started refuses the set."""
    smoked = {item["name"] for item in evidence["smoke"]["tested"]}
    found = {name: f"{_kind(name)}, no program" for name in candidate.files if not name.endswith(".whl")}
    for name in candidate.programs():
        by = ["the smoke"] if name in smoked else []
        by += [candidate.starts[name]] if name in candidate.starts else []
        if not by:
            raise Refused("NOT_STARTED", f"neither the smoke nor a native build job started {name}")
        found[name] = "started by " + " and by ".join(by)
    return found


def _show(proven: Mapping[str, str], candidate: CandidateSet) -> None:
    for name, proof in proven.items():
        print(f"release-publish: {name}: {proof}")
    for name, item in candidate.follows.items():
        print(f"release-publish: {name}: NOT in this set, follows later ({item['decided']}: {item['reason']})")


def _write(path: Path, value: object) -> None:
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as handle:
        handle.write(json.dumps(value, indent=2) + "\n")
    os.replace(handle.name, path)


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- the services -----------------------------------------------------------------------------------------------


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry a credential to another host."""

    def redirect_request(self, *_args: object, **_kwargs: object) -> None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _http(
    method: str, url: str, headers: Mapping[str, str] | None = None, body: bytes | None = None, wait: int = 60
) -> tuple[int, Any, bytes]:
    """One request; an HTTP error is an answer, and a missing answer stops the run without quoting it."""
    request = urllib.request.Request(url, data=body, method=method, headers=dict(headers or {}))
    try:
        with _OPENER.open(request, timeout=wait) as answer:
            return answer.status, answer.headers, answer.read()
    except urllib.error.HTTPError as error:
        with error:
            return error.code, error.headers, error.read()
    except OSError as error:
        where = urllib.parse.urlsplit(url)
        raise CannotRun(
            f"release-publish: no answer from {where.netloc}{where.path} ({type(error).__name__})"
        ) from None


def _expect(status: int, allowed: Sequence[int], what: str) -> None:
    if status not in allowed:
        raise CannotRun(f"release-publish: {what} answered {status}")


@dataclass(frozen=True)
class Step:
    """One change to the outside: what it is, whether it is already there, and how it is made."""

    what: str
    done: bool
    act: Callable[[], None]


class Index:
    """The package index."""

    def __init__(self, candidate: CandidateSet, endpoints: Endpoints) -> None:
        self.candidate, self.endpoints = candidate, endpoints

    def served(self) -> dict[str, str]:
        """The files of this set that the index already serves; other bytes under one name stop everything."""
        found: dict[str, str] = {}
        for name, version in sorted({_project(item) for item in self.candidate.packages()}):
            status, _, body = _http("GET", f"{self.endpoints.index}/{name}/{version}/json")
            _expect(status, (200, 404), f"the package index for {name} {version}")
            if status == 200:
                found |= {item["filename"]: item["digests"]["sha256"] for item in json.loads(body)["urls"]}
        for name in self.candidate.packages():
            if found.get(name, self.candidate.files[name]) != self.candidate.files[name]:
                raise Refused("INDEX_DIGEST_DIFFERS", f"the index serves {name} with other bytes")
        return found

    def steps(self) -> list[Step]:
        served = self.served()
        return [
            Step(f"upload {name}", name in served, lambda name=name: self.upload(name))  # type: ignore[misc]
            for name in self.candidate.packages()
        ]

    def upload(self, name: str) -> None:
        """Upload a private, checked copy with the pinned uploader and read its digest back."""
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / name
            shutil.copyfile(self.candidate.directory / name, copy)
            _require(
                _sha256(copy.read_bytes()) == self.candidate.files[name], "CANDIDATE_SET_INVALID", f"{name} changed"
            )
            run_uploader(copy, self.endpoints.upload, Path(folder))
        deadline, waits = time.monotonic() + self.endpoints.patience, False
        while name not in self.served():
            if time.monotonic() > deadline:
                raise CannotRun(f"release-publish: the index does not serve {name} yet; repeat the run")
            if not waits:
                limit = f"at most {self.endpoints.patience / 60:g} minutes"
                print(f"release-publish: {name} is uploaded; waiting until the index serves it, {limit}", flush=True)
                waits = True
            time.sleep(self.endpoints.pause)


def run_uploader(file: Path, url: str, folder: Path) -> None:
    """twine from hash-pinned wheels in an environment of its own; the token stays in the environment."""
    clean = {key: os.environ[key] for key in ("PATH", "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR") if key in os.environ}
    clean["HOME"] = str(folder)
    python = folder / "venv" / "bin" / "python"
    install = ["uv", "--no-config", "pip", "install", "--quiet", "--python", str(python), "--no-cache"]
    install += ["--only-binary", ":all:", "--require-hashes", "--requirement", str(UPLOADER)]
    for command in (["uv", "--no-config", "venv", "--quiet", str(folder / "venv")], install):
        if subprocess.run(command, env=clean, check=False, timeout=600).returncode:
            raise CannotRun("release-publish: the uploader cannot be installed")
    secret = {"TWINE_USERNAME": "__token__", "TWINE_PASSWORD": os.environ["PYPI_API_TOKEN"]}
    command = [str(python), "-I", "-m", "twine", "upload", "--non-interactive", "--disable-progress-bar"]
    command += ["--config-file", os.devnull, "--repository-url", url, str(file)]
    done = subprocess.run(command, env=clean | secret, capture_output=True, text=True, check=False, timeout=1800)
    if done.returncode:
        reason = re.findall(r"\b[45]\d\d [A-Z][\w ]+", done.stdout + done.stderr)
        raise CannotRun(f"release-publish: the upload of {file.name} failed ({reason[0] if reason else 'no status'})")


class Registry:
    """The container registry of one image."""

    def __init__(self, candidate: CandidateSet) -> None:
        assert candidate.images is not None and candidate.archive is not None
        self.candidate, self.images, self.archive = candidate, candidate.images, candidate.archive
        host, _, rest = self.images["image"].partition("/")
        if not rest or not ("." in host or ":" in host or host == "localhost"):
            host, rest = "registry-1.docker.io", self.images["image"] if rest else f"library/{host}"
        elif host == "docker.io":
            host = "registry-1.docker.io"
        scheme = "http" if host.split(":")[0] in ("localhost", "127.0.0.1") else "https"
        self.repository, self.base = rest, f"{scheme}://{host}/v2/{rest}/"
        self.authorization = ""

    def request(self, method: str, path: str, headers: Mapping[str, str], body: bytes | None = None) -> Any:
        def send() -> tuple[int, Any, bytes]:
            known = {"Authorization": self.authorization} if self.authorization else {}
            wait = 1800 if body else 60  # a registry answers a large blob only after it has stored it
            return _http(method, urllib.parse.urljoin(self.base, path), {**headers, **known}, body, wait)

        answer = send()
        if answer[0] == 401:
            self.authorization = self.authorize(answer[1].get("WWW-Authenticate", ""))
            answer = send()
        return answer

    def authorize(self, challenge: str) -> str:
        user, password = os.environ.get("DOCKER_USERNAME", ""), os.environ.get("DOCKER_PASSWORD", "")
        basic = "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode() if user and password else ""
        if challenge.lower().startswith("basic") and basic:
            return basic
        fields = dict(re.findall(r'(\w+)="([^"]*)"', challenge))
        realm = fields.get("realm", "")
        if not challenge.lower().startswith("bearer") or not realm.startswith(("https://", "http://127.0.0.1")):
            raise CannotRun("release-publish: the registry asks for a login that is not available")
        rights = "pull,push" if basic else "pull"
        query = {"service": fields.get("service", ""), "scope": f"repository:{self.repository}:{rights}"}
        status, _, body = _http(
            "GET", f"{realm}?{urllib.parse.urlencode(query)}", {"Authorization": basic} if basic else {}
        )
        _expect(status, (200,), "the login of the registry")
        document = json.loads(body)
        return "Bearer " + str(document.get("token") or document["access_token"])

    def manifest(self, reference: str) -> tuple[str, str, bytes] | None:
        """Digest, media type and bytes of an image index; the digest is computed from the bytes."""
        status, headers, body = self.request("GET", f"manifests/{reference}", {"Accept": INDEX_TYPES})
        _expect(status, (200, 404), f"the registry for {self.repository}:{reference}")
        return ("sha256:" + _sha256(body), headers.get("Content-Type", ""), body) if status == 200 else None

    def steps(self) -> list[Step]:
        index = self.images["index"]
        # The index goes up last, so a registry that serves it has everything it names.
        steps = [Step(f"upload the images {index}", self.manifest(index) is not None, self.upload)]
        for tag in (self.candidate.version, *(["latest"] if self.candidate.latest else [])):
            present = self.manifest(tag)
            if tag != "latest" and present and present[0] != index:
                raise Refused("IMAGE_TAG_TAKEN", f"the tag {tag} already names another image")
            done = present is not None and present[0] == index
            steps.append(Step(f"set the image tag {tag}", done, lambda tag=tag: self.put(tag)))  # type: ignore[misc]
        return steps

    def upload(self) -> None:
        """Send the blobs that are missing, then the manifests by digest, then the index by digest."""
        for digest in self.archive.blobs:
            status, _, _ = self.request("HEAD", f"blobs/{digest}", {})
            _expect(status, (200, 307, 404), f"the registry for the blob {digest}")
            if status == 404:
                self.send(digest)
        for digest, media, content in self.archive.manifests:
            status, _, _ = self.request("PUT", f"manifests/{digest}", {"Content-Type": media}, content)
            _expect(status, (200, 201), f"the registry for the image {digest}")
        self.put(self.images["index"])

    def send(self, digest: str) -> None:
        """One blob in one request; the registry compares the bytes with the digest.

        A registry token lives for minutes only, so each blob starts with a new one. When the registry still
        answers 401, ``request`` takes another token and sends the same bytes once more.
        """
        self.authorization = ""
        status, headers, _ = self.request("POST", "blobs/uploads/", {}, b"")
        _expect(status, (202,), "the registry for a new upload")
        place = urllib.parse.urljoin(self.base, headers.get("Location", ""))
        if urllib.parse.urlsplit(place)[:2] != urllib.parse.urlsplit(self.base)[:2]:
            raise CannotRun("release-publish: the registry sends the upload to another host")
        place += ("&" if "?" in place else "?") + urllib.parse.urlencode({"digest": digest})
        kind = {"Content-Type": "application/octet-stream"}
        status, _, _ = self.request("PUT", place, kind, self.archive.blob(digest))
        _expect(status, (201,), f"the registry for the blob {digest}")

    def put(self, reference: str) -> None:
        """Store the image index under a digest or a tag and read the digest back."""
        digest, media, content = self.archive.index
        status, _, _ = self.request("PUT", f"manifests/{reference}", {"Content-Type": media}, content)
        _expect(status, (200, 201), f"the registry for {reference}")
        present = self.manifest(reference)
        if present is None or present[0] != digest:
            raise Refused("IMAGE_DIGEST_DIFFERS", f"{reference} does not name the image that was set")


class GitHub:
    """The drafted release of one tag."""

    def __init__(self, candidate: CandidateSet, endpoints: Endpoints) -> None:
        assert candidate.github is not None
        self.candidate, self.tag = candidate, candidate.github["tag"]
        self.base = f"{endpoints.github}/repos/{candidate.github['repository']}"
        self.headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {os.environ['GH_TOKEN']}",
            "Content-Type": "application/json",
        }

    def ask(self, path: str, method: str = "GET", body: object = None) -> Any:
        content = None if body is None else json.dumps(body).encode()
        status, _, answer = _http(method, self.base + path, self.headers, content)
        _expect(status, (200,), f"GitHub for {method} {path.split('?')[0]}")
        return json.loads(answer)

    def release(self) -> dict[str, Any]:
        found, page = [], 1
        while batch := self.ask(f"/releases?per_page=100&page={page}"):
            found += [item for item in batch if item["tag_name"] == self.tag]
            page += 1
        if len(found) != 1:
            raise Refused("RELEASE_NOT_FOUND", f"GitHub holds {len(found)} releases for {self.tag}")
        return dict(found[0])

    def steps(self) -> list[Step]:
        target = self.ask(f"/git/ref/tags/{self.tag}")["object"]
        if target["type"] == "tag":
            target = self.ask(f"/git/tags/{target['sha']}")["object"]
        if target["sha"] != self.candidate.commit:
            raise Refused("RELEASE_TAG_DIFFERS", f"the tag {self.tag} does not name the commit of the set")
        release = self.release()
        return [Step(f"make the GitHub release {self.tag} public", not release["draft"], self.publish)]

    def publish(self) -> None:
        latest = "true" if self.candidate.latest else "false"
        self.ask(f"/releases/{self.release()['id']}", "PATCH", {"draft": False, "make_latest": latest})
        _require(not self.release()["draft"], "RELEASE_NOT_FOUND", f"the release {self.tag} is still a draft")


# --- the run ----------------------------------------------------------------------------------------------------


def required_settings(candidate: CandidateSet, *, execute: bool) -> list[str]:
    names = ["GH_TOKEN"] if candidate.github else []
    if execute:
        names += ["PYPI_API_TOKEN"] if candidate.packages() else []
        names += ["DOCKER_USERNAME", "DOCKER_PASSWORD"] if candidate.images else []
    return [name for name in names if not os.environ.get(name)]


def publish(candidate: CandidateSet, evidence: Mapping[str, Any], endpoints: Endpoints, *, execute: bool) -> None:
    """Check the evidence, read the state of every part, then do the open steps in order."""
    check_evidence(evidence, candidate)
    proven = proofs(evidence, candidate)
    if missing := required_settings(candidate, execute=execute):
        raise CannotRun(f"release-publish: not set in the environment: {', '.join(missing)}")
    _show(proven, candidate)
    signed = evidence["sign_off"]
    note = f": {signed['note']}" if "note" in signed else ""
    print(f"release-publish: signed off by {signed['by']} at {signed['at']}{note}")
    # Every part is read before the first change, so a wrong digest anywhere leaves everything as it was.
    steps = Index(candidate, endpoints).steps() if candidate.packages() else []
    steps += Registry(candidate).steps() if candidate.images else []
    steps += GitHub(candidate, endpoints).steps() if candidate.github else []
    for number, step in enumerate(steps, 1):
        label = f"release-publish: {number}/{len(steps)} {step.what}: "
        if step.done or not execute:
            print(label + ("already done" if step.done else "would do"), flush=True)
            continue
        step.act()
        print(label + "done", flush=True)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="release-publish", description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    record, sign, run = (commands.add_parser(name) for name in ("record", "sign-off", "run"))
    for command in (record, sign, run):
        command.add_argument("--set", type=Path, required=True, dest="directory", help="the candidate set")
    record.add_argument("--smoke", type=Path, required=True, help="the smoke result as JSON")
    record.add_argument("--out", type=Path, required=True, help="the evidence file to write")
    record.add_argument(
        "--follows", action="append", default=[], metavar="FILE=DATE", help="accept a file that the set announces"
    )
    sign.add_argument("--evidence", type=Path, required=True)
    sign.add_argument("--by", required=True, help="who signs off")
    sign.add_argument("--note", help="the words and the time of the approval, when another person gave it")
    run.add_argument("--evidence", type=Path, required=True)
    mode = run.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="print the steps and change nothing (the default)")
    mode.add_argument("--execute", action="store_true", help="do the open steps")
    args = parser.parse_args(argv)
    try:
        candidate = load_set(args.directory)
        if args.command == "record":
            smoke = check_smoke(_json_object(args.smoke, "EVIDENCE_INVALID"), candidate)
            accepted = dict(item.rpartition("=")[::2] for item in args.follows)
            check_follows(accepted, candidate)
            evidence = {"schema": SCHEMA, "candidate_set": candidate.digest, "commit": candidate.commit, "smoke": smoke}
            evidence |= {"follows": accepted} if accepted else {}
            _write(args.out, evidence)
            print(
                f"release-publish: recorded a {'passed' if smoke['passed'] else 'failed'} smoke of {candidate.digest}"
            )
            return 0
        evidence = _json_object(args.evidence, "EVIDENCE_INVALID")
        if args.command == "sign-off":
            check_evidence(evidence, candidate, signed=False)
            _show(proofs(evidence, candidate), candidate)
            _require(args.note is None or args.note.strip(), "EVIDENCE_INVALID", "the note is empty")
            sign_off = {"by": args.by, "at": _now(), "approves": approval(evidence)}
            sign_off |= {} if args.note is None else {"note": args.note}
            _write(args.evidence, evidence | {"sign_off": sign_off})
            print(f"release-publish: {args.by} signed off {candidate.digest}")
            return 0
        publish(candidate, evidence, ENDPOINTS, execute=args.execute)
    except Refused as refusal:
        print(f"release-publish: {refusal}")
        return 1
    return 0
