"""release-publish publishes one signed-off candidate set and nothing else (PIPE-RELEASE-R029.7)."""

from __future__ import annotations

import hashlib
import json
import io
import tarfile
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.release import publish

pytestmark = pytest.mark.spec("PIPE-RELEASE-R029.7")

COMMIT = "a" * 40
WHEEL, SDIST = "demo-1.2.3-py3-none-any.whl", "demo-1.2.3.tar.gz"
SMOKE = {"passed": True, "finished_at": "2026-01-01T00:00:00Z", "checks": [{"name": "start", "passed": True}]}
SECRETS = {
    "PYPI_API_TOKEN": "index-secret",
    "DOCKER_USERNAME": "u",
    "DOCKER_PASSWORD": "image-secret",
    "GH_TOKEN": "gh",
}


def sha(content: bytes) -> str:
    return "sha256:" + hashlib.sha256(content).hexdigest()


INDEX_TYPE = "application/vnd.oci.image.index.v1+json"
MANIFEST_TYPE = "application/vnd.oci.image.manifest.v1+json"
ARCHIVE = "server.oci.tar"
LAYERS = [b"base", b"amd64 program", b"arm64 program", b"amd64 settings", b"arm64 settings"]


def manifest(settings: bytes, *layers: bytes) -> bytes:
    named = [{"digest": sha(layer)} for layer in layers]
    return json.dumps({"mediaType": MANIFEST_TYPE, "config": {"digest": sha(settings)}, "layers": named}).encode()


AMD_IMAGE, ARM_IMAGE = manifest(LAYERS[3], LAYERS[0], LAYERS[1]), manifest(LAYERS[4], LAYERS[0], LAYERS[2])
AMD, ARM = sha(AMD_IMAGE), sha(ARM_IMAGE)
PLATFORMS = {"linux/amd64": AMD, "linux/arm64": ARM}
IMAGE_INDEX = json.dumps(
    {
        "mediaType": INDEX_TYPE,
        "manifests": [
            {"mediaType": MANIFEST_TYPE, "digest": AMD, "platform": {"os": "linux", "architecture": "amd64"}},
            {"mediaType": MANIFEST_TYPE, "digest": ARM, "platform": {"os": "linux", "architecture": "arm64"}},
        ],
    }
).encode()


def write_archive(path: Path, *more: bytes, leave_out: bytes = b"", index: bytes = IMAGE_INDEX) -> None:
    contents = [item for item in (*LAYERS, AMD_IMAGE, ARM_IMAGE, index, *more) if item != leave_out]
    files = {f"blobs/sha256/{sha(item)[7:]}": item for item in contents}
    files["index.json"] = json.dumps({"manifests": [{"digest": sha(index)}]}).encode()
    with tarfile.open(path, "w") as archive:
        for name, content in files.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))


class Outside:
    """A package index, a registry with a token login and the GitHub releases, on one local port."""

    def __init__(self) -> None:
        self.files: dict[str, str] = {}
        self.tags = {"latest": b'{"manifests": []}'}
        self.blobs = {sha(LAYERS[0])}
        self.upload_host = ""
        self.tokens, self.ends_at_blob, self.sent = 0, 0, []  # type: tuple[int, int, list[tuple[str, int, int]]]
        self.draft, self.commit, self.make_latest = True, COMMIT, ""
        self.requests: list[tuple[str, str]] = []
        self.broken: Callable[[str, str], bool] = lambda method, path: False
        outside = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: object) -> None:
                pass

            def answer(self, status: int, body: bytes = b"{}", **headers: str) -> None:
                self.send_response(status)
                for key, value in headers.items():
                    self.send_header(key.replace("_", "-"), value)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def handle_any(self) -> None:
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                path = self.path.split("?")[0]
                outside.requests.append((self.command, path))
                if outside.broken(self.command, path):
                    self.answer(500)
                elif path.startswith("/pypi/"):
                    urls = [{"filename": n, "digests": {"sha256": d}} for n, d in outside.files.items()]
                    self.answer(200 if urls else 404, json.dumps({"urls": urls}).encode())
                elif path == "/token":
                    outside.tokens += 1
                    self.answer(200, json.dumps({"token": f"short-{outside.tokens}"}).encode())
                elif path.startswith("/v2/"):
                    self.registry(path, body)
                else:
                    self.github(path, body)

            def registry(self, path: str, body: bytes) -> None:
                reference = path.rsplit("/", 1)[1]
                valid = self.headers.get("Authorization") == f"Bearer short-{outside.tokens}"
                if "/blobs/uploads/" in path and self.command == "PUT" and valid:
                    # The token ends while the bytes of this blob are on their way.
                    valid = len(outside.sent) + 1 != outside.ends_at_blob
                    outside.sent.append((sha(body), len(body), outside.tokens))
                if not valid:
                    outside.requests.pop()  # refused, so it changed nothing
                    realm = f'Bearer realm="{outside.url}/token",service="registry"'
                    self.answer(401, WWW_Authenticate=realm)
                    return
                if self.command == "HEAD":
                    self.answer(200 if reference in outside.blobs else 404, b"")
                    return
                if self.command == "POST":
                    self.answer(202, Location=f"{outside.upload_host}/v2/team/demo/blobs/uploads/one?state=x")
                    return
                if "/blobs/uploads/" in path:
                    digest = self.path.partition("&digest=")[2].replace("%3A", ":")
                    assert digest == sha(body)
                    outside.blobs.add(digest)
                    self.answer(201)
                    return
                if self.command == "PUT":
                    # A registry refuses an index or an image whose parts it does not hold.
                    held = json.loads(body)
                    parts = [held["config"], *held["layers"]] if "config" in held else held["manifests"]
                    known = outside.blobs | {sha(item) for item in outside.tags.values()}
                    if not {part["digest"] for part in parts} <= known:
                        self.answer(400)
                        return
                    outside.tags[reference] = body
                    self.answer(201)
                    return
                found = outside.tags.get(reference) or next(
                    (item for item in outside.tags.values() if sha(item) == reference), None
                )
                self.answer(
                    200 if found else 404, found or b"{}", Content_Type="application/vnd.oci.image.index.v1+json"
                )

            def github(self, path: str, body: bytes) -> None:
                assert self.headers["Authorization"] == "Bearer gh"
                if self.command == "PATCH":
                    change = json.loads(body)
                    outside.draft, outside.make_latest = change["draft"], change["make_latest"]
                    self.answer(200)
                elif path.endswith("/git/ref/tags/v1.2.3"):
                    self.answer(200, b'{"object": {"type": "tag", "sha": "t"}}')
                elif path.endswith("/git/tags/t"):
                    self.answer(200, json.dumps({"object": {"type": "commit", "sha": outside.commit}}).encode())
                else:
                    first = "page=1" in self.path.split("&")
                    release = {"id": 7, "tag_name": "v1.2.3", "draft": outside.draft}
                    self.answer(200, json.dumps([release] if first else []).encode())

            do_GET = do_HEAD = do_PUT = do_PATCH = do_POST = handle_any  # noqa: N815 - the names http.server calls

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def changes(self) -> list[tuple[str, str]]:
        return [(method, path) for method, path in self.requests if method not in ("GET", "HEAD")]


@pytest.fixture
def outside(monkeypatch: pytest.MonkeyPatch) -> Iterator[Outside]:
    service = Outside()
    ends = publish.Endpoints(f"{service.url}/pypi", f"{service.url}/upload", service.url, patience=0.05, pause=0.01)
    monkeypatch.setattr(publish, "ENDPOINTS", ends)
    for name, value in SECRETS.items():
        monkeypatch.setenv(name, value)

    def upload(file: Path, url: str, folder: Path) -> None:
        assert url == f"{service.url}/upload"
        service.requests.append(("POST", file.name))
        if service.broken("POST", file.name):
            raise CannotRun("the upload failed")
        service.files[file.name] = hashlib.sha256(file.read_bytes()).hexdigest()

    monkeypatch.setattr(publish, "run_uploader", upload)
    yield service
    service.server.shutdown()
    service.server.server_close()


def seal(folder: Path) -> None:
    lines = [f"{sha(p.read_bytes())[7:]}  {p.name}" for p in sorted(folder.iterdir()) if p.name != "SHA256SUMS"]
    (folder / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def candidate(tmp_path: Path, outside: Outside) -> Path:
    folder = tmp_path / "set"
    folder.mkdir()
    (folder / WHEEL).write_bytes(b"wheel")
    (folder / SDIST).write_bytes(b"source")
    write_archive(folder / ARCHIVE)
    host = outside.url.removeprefix("http://")
    images = {"image": f"{host}/team/demo", "file": ARCHIVE, "index": sha(IMAGE_INDEX), "platforms": PLATFORMS}
    data = {"commit": COMMIT, "version": "1.2.3", "latest": True, "images": images}
    data["github_release"] = {"repository": "team/demo", "tag": "v1.2.3"}
    data["starts"] = [{"name": "linux/arm64", "digest": ARM, "by": "native job", "steps": publish.START_STEPS}]
    (folder / "candidate.json").write_text(json.dumps(data), encoding="utf-8")
    seal(folder)
    return folder


def smoke_file(tmp_path: Path, **changes: Any) -> Path:
    tested = [{"name": WHEEL, "digest": sha(b"wheel")}, {"name": "linux/amd64", "digest": AMD}]
    path = tmp_path / "smoke.json"
    path.write_text(json.dumps({**SMOKE, "tested": tested, **changes}), encoding="utf-8")
    return path


def record(candidate: Path, tmp_path: Path, **changes: Any) -> tuple[int, Path]:
    out = tmp_path / "evidence.json"
    smoke = smoke_file(tmp_path, **changes)
    return publish.main(["record", "--set", str(candidate), "--smoke", str(smoke), "--out", str(out)]), out


@pytest.fixture
def evidence(candidate: Path, tmp_path: Path) -> Path:
    code, out = record(candidate, tmp_path)
    assert code == 0
    assert publish.main(["sign-off", "--set", str(candidate), "--evidence", str(out), "--by", "owner"]) == 0
    return out


def run(candidate: Path, evidence: Path, *options: str) -> int:
    return publish.main(["run", "--set", str(candidate), "--evidence", str(evidence), *options])


def test_the_default_changes_nothing_and_execute_publishes_in_order(
    candidate: Path, evidence: Path, outside: Outside, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(candidate, evidence) == 0
    out = capsys.readouterr().out
    assert out.count("would do") == 6 and "already done" not in out and not outside.changes()
    assert f"{SDIST}: source archive, no program" in out and f"{WHEEL}: started by the smoke" in out
    assert "linux/arm64: started by native job" in out

    assert run(candidate, evidence, "--execute") == 0
    manifests, uploads = "/v2/team/demo/manifests/", "/v2/team/demo/blobs/uploads/"
    assert outside.changes() == [
        ("POST", WHEEL),
        ("POST", SDIST),
        # The shared layer is already there; the index goes up after everything it names.
        *[("POST", uploads), ("PUT", uploads + "one")] * 4,
        ("PUT", manifests + AMD),
        ("PUT", manifests + ARM),
        ("PUT", manifests + sha(IMAGE_INDEX)),
        ("PUT", manifests + "1.2.3"),
        ("PUT", manifests + "latest"),
        ("PATCH", "/repos/team/demo/releases/7"),
    ]
    assert outside.tags["1.2.3"] == outside.tags["latest"] == IMAGE_INDEX
    assert (outside.draft, outside.make_latest) == (False, "true")
    capsys.readouterr()
    assert run(candidate, evidence, "--execute") == 0
    assert capsys.readouterr().out.count("already done") == 6 and len(outside.changes()) == 16


@pytest.mark.parametrize("stop", range(16))
def test_a_run_that_stopped_at_any_step_is_completed_by_a_repeat(
    stop: int, candidate: Path, evidence: Path, outside: Outside
) -> None:
    def broken(method: str, _path: str) -> bool:
        return method != "GET" and len(outside.changes()) == stop + 1

    outside.broken = broken
    with pytest.raises(CannotRun):
        run(candidate, evidence, "--execute")
    assert len(outside.changes()) == stop + 1
    outside.broken = lambda method, path: False
    assert run(candidate, evidence, "--execute") == 0
    # The request that failed is made twice. A blob upload also starts again, and the images of one step are named
    # again (requests 10 to 12: two manifests and the index). No finished package, blob or tag is sent twice.
    blob = stop in (3, 5, 7, 9)
    assert len(outside.changes()) == 17 + (1 if blob else {11: 1, 12: 2}.get(stop, 0))
    assert set(outside.files) == {WHEEL, SDIST} and outside.tags["latest"] == IMAGE_INDEX and not outside.draft


def test_nothing_is_contacted_before_the_evidence_vouches_for_the_set(
    candidate: Path, evidence: Path, tmp_path: Path, outside: Outside, capsys: pytest.CaptureFixture[str]
) -> None:
    signed = json.loads(evidence.read_text(encoding="utf-8"))

    def refused(code: str, value: dict) -> None:
        evidence.write_text(json.dumps(value), encoding="utf-8")
        assert run(candidate, evidence, "--execute") == 1
        assert f"release-publish: {code}: " in capsys.readouterr().out
        assert not outside.requests

    refused("NOT_SIGNED_OFF", {key: value for key, value in signed.items() if key != "sign_off"})
    refused("EVIDENCE_FOR_OTHER_SET", signed | {"candidate_set": "0" * 64})
    refused("EVIDENCE_FOR_OTHER_SET", signed | {"commit": "b" * 40})
    later = signed["smoke"] | {"finished_at": "2026-01-02T00:00:00Z"}
    refused("SIGN_OFF_STALE", signed | {"smoke": later})
    failed = signed["smoke"] | {"passed": False, "checks": [{"name": "start", "passed": False}]}
    refused("SMOKE_FAILED", signed | {"smoke": failed})
    refused("EVIDENCE_INVALID", signed | {"extra": 1})
    refused("EVIDENCE_INVALID", signed | {"smoke": signed["smoke"] | {"passed": False}})
    evidence.write_text("{", encoding="utf-8")
    assert run(candidate, evidence) == 1 and not outside.requests


@pytest.mark.parametrize("change", ["byte", "extra", "missing", "folder", "link", "sums", "candidate", "kind"])
def test_a_directory_that_differs_from_its_sums_is_no_candidate_set(
    change: str, candidate: Path, evidence: Path, outside: Outside, capsys: pytest.CaptureFixture[str]
) -> None:
    if change == "byte":
        (candidate / WHEEL).write_bytes(b"other")
    elif change == "extra":
        (candidate / "demo-1.2.3-py3-none-win_amd64.whl").write_bytes(b"late")
    elif change == "missing":
        (candidate / SDIST).unlink()
    elif change == "folder":
        (candidate / "more").mkdir()
    elif change == "link":
        (candidate / "more").symlink_to(candidate / WHEEL)
    elif change == "kind":
        (candidate / "server.exe").write_bytes(b"a program that no proof names")
        seal(candidate)
    elif change == "sums":
        (candidate / "SHA256SUMS").write_text("no digest\n", encoding="utf-8")
    else:
        (candidate / "candidate.json").write_text('{"commit": "x"}', encoding="utf-8")
        seal(candidate)
    assert run(candidate, evidence, "--execute") == 1
    assert "CANDIDATE_SET_INVALID" in capsys.readouterr().out and not outside.requests


NATIVE, SYMBOL_FILE = "demo-1.2.3-cp39-abi3-win_amd64.whl", "symbols-windows-abc123.tar.zst"


@pytest.mark.parametrize(
    ("fault", "code"),
    [
        ("", ""),
        ("no entry", "SYMBOLS_MISSING"),
        ("no file", "SYMBOLS_MISSING"),
        ("not named", "CANDIDATE_SET_INVALID"),
        ("other build-id", "CANDIDATE_SET_INVALID"),
        ("unknown wheel", "CANDIDATE_SET_INVALID"),
    ],
)
def test_a_platform_wheel_without_its_symbol_file_is_not_recorded(
    candidate: Path, tmp_path: Path, outside: Outside, capsys: pytest.CaptureFixture[str], fault: str, code: str
) -> None:
    (candidate / NATIVE).write_bytes(b"native")
    entry = {"name": NATIVE, "file": SYMBOL_FILE, "build_id": "abc123"}
    if fault != "no file":
        (candidate / SYMBOL_FILE).write_bytes(b"symbols")
    if fault == "not named":
        (candidate / "symbols-windows-def456.tar.zst").write_bytes(b"more")
    entry |= {"other build-id": {"build_id": "def456"}, "unknown wheel": {"name": "other.whl"}}.get(fault, {})
    data = json.loads((candidate / "candidate.json").read_text(encoding="utf-8"))
    data["symbols"] = [] if fault == "no entry" else [entry]
    (candidate / "candidate.json").write_text(json.dumps(data), encoding="utf-8")
    seal(candidate)
    status, out = record(candidate, tmp_path)
    assert (status, out.exists()) == ((1, False) if fault else (0, True))
    assert code in capsys.readouterr().out and not outside.requests


def test_other_bytes_anywhere_outside_stop_the_run_before_the_first_change(
    candidate: Path, evidence: Path, outside: Outside, capsys: pytest.CaptureFixture[str]
) -> None:
    def refused(code: str) -> None:
        assert run(candidate, evidence, "--execute") == 1
        assert f"release-publish: {code}: " in capsys.readouterr().out
        assert not outside.changes()

    outside.files[SDIST] = "0" * 64
    refused("INDEX_DIGEST_DIFFERS")
    outside.files.clear()
    outside.tags["1.2.3"] = b'{"manifests": []}'
    refused("IMAGE_TAG_TAKEN")
    del outside.tags["1.2.3"]
    outside.commit = "b" * 40
    refused("RELEASE_TAG_DIFFERS")


@pytest.mark.parametrize("change", ["platform", "missing", "more", "other index", "no archive", "second archive"])
def test_the_image_archive_must_be_exactly_the_images_of_the_set(
    change: str, candidate: Path, evidence: Path, outside: Outside, capsys: pytest.CaptureFixture[str]
) -> None:
    code = "IMAGE_DIGEST_DIFFERS"
    if change == "platform":
        data = json.loads((candidate / "candidate.json").read_text(encoding="utf-8"))
        data["images"]["platforms"]["linux/arm64"] = sha(b"other")
        (candidate / "candidate.json").write_text(json.dumps(data), encoding="utf-8")
    elif change == "missing":
        write_archive(candidate / ARCHIVE, leave_out=LAYERS[1])
    elif change == "more":
        write_archive(candidate / ARCHIVE, b"a layer that no image names")
    elif change == "other index":
        write_archive(candidate / ARCHIVE, index=IMAGE_INDEX + b" ")
    else:
        code = "CANDIDATE_SET_INVALID"
        if change == "no archive":
            (candidate / ARCHIVE).unlink()
        else:
            write_archive(candidate / "second.oci.tar")
    seal(candidate)
    assert run(candidate, evidence, "--execute") == 1
    assert f"release-publish: {code}: " in capsys.readouterr().out and not outside.requests


def test_an_upload_that_leaves_the_registry_stops_without_the_credential(
    candidate: Path, evidence: Path, outside: Outside
) -> None:
    outside.upload_host = "http://other.invalid"
    with pytest.raises(CannotRun, match="another host"):
        run(candidate, evidence, "--execute")
    assert "1.2.3" not in outside.tags and outside.draft


def change_starts(candidate: Path, change: Callable[[list], list]) -> None:
    data = json.loads((candidate / "candidate.json").read_text(encoding="utf-8"))
    data["starts"] = change(data["starts"])
    (candidate / "candidate.json").write_text(json.dumps(data), encoding="utf-8")
    seal(candidate)


def test_a_token_that_ends_during_a_blob_is_renewed_and_the_same_bytes_are_sent_again(
    candidate: Path, tmp_path: Path, outside: Outside
) -> None:
    large = b"x" * 20_000_000
    image = manifest(LAYERS[3], LAYERS[0], large)
    index = json.dumps(
        {
            "mediaType": INDEX_TYPE,
            "manifests": [
                {
                    "mediaType": MANIFEST_TYPE,
                    "digest": sha(image),
                    "platform": {"os": "linux", "architecture": "amd64"},
                }
            ],
        }
    ).encode()
    files = {item: f"blobs/sha256/{sha(item)[7:]}" for item in (large, LAYERS[3], LAYERS[0], image, index)}
    with tarfile.open(candidate / ARCHIVE, "w") as archive:
        for content, name in [
            *files.items(),
            (json.dumps({"manifests": [{"digest": sha(index)}]}).encode(), "index.json"),
        ]:
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    data = json.loads((candidate / "candidate.json").read_text(encoding="utf-8"))
    data["images"] |= {"index": sha(index), "platforms": {"linux/amd64": sha(image)}}
    data["starts"] = [{"name": "linux/amd64", "digest": sha(image), "by": "job", "steps": publish.START_STEPS}]
    (candidate / "candidate.json").write_text(json.dumps(data), encoding="utf-8")
    seal(candidate)
    outside.ends_at_blob = 1 + sorted([sha(large), sha(LAYERS[3])]).index(sha(large))
    _, out = record(candidate, tmp_path, tested=[{"name": WHEEL, "digest": sha(b"wheel")}])
    publish.main(["sign-off", "--set", str(candidate), "--evidence", str(out), "--by", "owner"])
    assert run(candidate, out, "--execute") == 0
    first, second = (item for item in outside.sent if item[0] == sha(large))
    # The same 20 MB, and a newer token.
    assert first[:2] == second[:2] == (sha(large), len(large)) and second[2] > first[2]
    assert outside.tags["1.2.3"] == index
    # Each blob starts with a token of its own.
    assert len({token for _, _, token in outside.sent}) == len(outside.sent) == 3


def test_the_evidence_keeps_the_words_of_the_approval(
    candidate: Path, evidence: Path, outside: Outside, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run(candidate, evidence) == 0 and "signed off by owner at " in capsys.readouterr().out
    words = "the owner wrote on 2026-01-01 at 10:00: release it"
    sign = ["sign-off", "--set", str(candidate), "--evidence", str(evidence), "--by", "deputy", "--note"]
    assert publish.main([*sign, words]) == 0
    assert json.loads(evidence.read_text(encoding="utf-8"))["sign_off"]["note"] == words
    capsys.readouterr()
    assert run(candidate, evidence) == 0
    assert words in capsys.readouterr().out
    before = evidence.read_bytes()
    assert publish.main([*sign, " "]) == 1 and "EVIDENCE_INVALID" in capsys.readouterr().out
    assert evidence.read_bytes() == before


def test_a_program_that_nothing_started_is_neither_signed_off_nor_published(
    candidate: Path, tmp_path: Path, outside: Outside, capsys: pytest.CaptureFixture[str]
) -> None:
    change_starts(candidate, lambda _starts: [])
    _, out = record(candidate, tmp_path)
    assert publish.main(["sign-off", "--set", str(candidate), "--evidence", str(out), "--by", "owner"]) == 1
    assert "NOT_STARTED: neither the smoke nor a native build job started linux/arm64" in capsys.readouterr().out
    evidence = json.loads(out.read_text(encoding="utf-8"))
    evidence["sign_off"] = {"by": "owner", "at": "now", "approves": publish.approval(evidence)}
    out.write_text(json.dumps(evidence), encoding="utf-8")
    assert run(candidate, out, "--execute") == 1
    assert "NOT_STARTED" in capsys.readouterr().out and not outside.requests


LATER = "demo-1.2.3-py3-none-macosx_11_0_arm64.whl"
ENTRY = {"name": LATER, "decided": "2026-01-02", "reason": "the machine is too small"}


def announce(candidate: Path, *entries: dict) -> None:
    data = json.loads((candidate / "candidate.json").read_text(encoding="utf-8"))
    (candidate / "candidate.json").write_text(json.dumps(data | {"follows": list(entries)}), encoding="utf-8")
    seal(candidate)


def test_a_file_that_follows_later_is_named_by_hand_and_shown_at_every_step(
    candidate: Path, tmp_path: Path, outside: Outside, capsys: pytest.CaptureFixture[str]
) -> None:
    announce(candidate, ENTRY)
    out = tmp_path / "evidence.json"
    command = ["record", "--set", str(candidate), "--smoke", str(smoke_file(tmp_path)), "--out", str(out)]
    for named in ([], [f"{LATER}=2026-01-03"], [f"{LATER}=2026-01-02", f"{SDIST}=2026-01-02"], [LATER]):
        assert publish.main(command + [word for item in named for word in ("--follows", item)]) == 1
        assert f"FOLLOWS_NOT_ACCEPTED: the set announces {LATER}=2026-01-02" in capsys.readouterr().out
        assert not out.exists()

    assert publish.main([*command, "--follows", f"{LATER}=2026-01-02"]) == 0
    assert publish.main(["sign-off", "--set", str(candidate), "--evidence", str(out), "--by", "owner"]) == 0
    line = f"{LATER}: NOT in this set, follows later (2026-01-02: the machine is too small)"
    assert line in capsys.readouterr().out
    assert run(candidate, out, "--execute") == 0
    assert line in capsys.readouterr().out and set(outside.files) == {WHEEL, SDIST}

    # The sign-off covers what follows, and evidence that no longer names it is refused.
    signed = json.loads(out.read_text(encoding="utf-8"))
    out.write_text(json.dumps({key: value for key, value in signed.items() if key != "follows"}), encoding="utf-8")
    assert run(candidate, out) == 1 and "FOLLOWS_NOT_ACCEPTED" in capsys.readouterr().out


def test_nothing_can_be_named_that_the_set_does_not_announce(
    candidate: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    command = ["record", "--set", str(candidate), "--smoke", str(smoke_file(tmp_path)), "--out", str(tmp_path / "e")]
    assert publish.main([*command, "--follows", f"{LATER}=2026-01-02"]) == 1
    assert "FOLLOWS_NOT_ACCEPTED: the set announces nothing" in capsys.readouterr().out


@pytest.mark.parametrize(
    "entry",
    [
        {"name": WHEEL},
        {"name": LATER.replace("1.2.3", "1.2.4")},
        {"name": "macOS"},
        {"decided": "soon"},
        {"reason": ""},
        {"extra": "x"},
    ],
)
def test_an_announced_file_is_absent_dated_and_of_this_version(
    entry: dict, candidate: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    announce(candidate, ENTRY | entry)
    assert record(candidate, tmp_path)[0] == 1
    assert "CANDIDATE_SET_INVALID" in capsys.readouterr().out


@pytest.mark.parametrize("change", [{"digest": AMD}, {"steps": ["start", "write", "start", "read"]}, {"by": ""}])
def test_a_start_proof_counts_only_for_its_digest_and_with_every_step(
    change: dict, candidate: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    change_starts(candidate, lambda starts: [starts[0] | change])
    assert record(candidate, tmp_path)[0] == 1
    assert "CANDIDATE_SET_INVALID" in capsys.readouterr().out


def test_an_upload_counts_only_when_the_index_serves_it(
    candidate: Path,
    evidence: Path,
    outside: Outside,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(publish, "run_uploader", lambda file, url, folder: None)
    with pytest.raises(CannotRun, match="does not serve"):
        run(candidate, evidence, "--execute")
    assert not outside.changes()
    assert capsys.readouterr().out.count("waiting until the index serves it") == 1


def test_images_and_the_github_release_are_optional(
    candidate: Path, tmp_path: Path, outside: Outside, monkeypatch: pytest.MonkeyPatch
) -> None:
    (candidate / "candidate.json").write_text(
        json.dumps({"commit": COMMIT, "version": "1.2.3", "latest": True}), encoding="utf-8"
    )
    (candidate / ARCHIVE).unlink()
    seal(candidate)
    for name in ("GH_TOKEN", "DOCKER_USERNAME", "DOCKER_PASSWORD"):
        monkeypatch.delenv(name)
    _, out = record(candidate, tmp_path, tested=[{"name": WHEEL, "digest": sha(b"wheel")}])
    publish.main(["sign-off", "--set", str(candidate), "--evidence", str(out), "--by", "owner"])
    assert run(candidate, out, "--execute") == 0
    assert outside.changes() == [("POST", WHEEL), ("POST", SDIST)]


def test_the_smoke_and_the_sign_off_are_recorded_only_for_the_bytes_of_the_set(
    candidate: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    detail = [{"name": "start", "passed": True, "detail": "with another package"}]
    assert record(candidate, tmp_path, checks=detail)[0] == 0
    assert record(candidate, tmp_path, tested=[{"name": WHEEL, "digest": AMD}])[0] == 1
    assert "TESTED_OTHER_BYTES" in capsys.readouterr().out
    for changes in ({"tested": []}, {"checks": []}, {"passed": False}, {"finished_at": 1}, {"more": 1}):
        assert record(candidate, tmp_path, **changes)[0] == 1
        assert "EVIDENCE_INVALID" in capsys.readouterr().out
    code, out = record(candidate, tmp_path, passed=False, checks=[{"name": "start", "passed": False}])
    assert code == 0
    assert publish.main(["sign-off", "--set", str(candidate), "--evidence", str(out), "--by", "owner"]) == 1
    assert "SMOKE_FAILED" in capsys.readouterr().out and "sign_off" not in out.read_text(encoding="utf-8")


def test_a_missing_credential_stops_before_any_contact(
    candidate: Path, evidence: Path, outside: Outside, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("PYPI_API_TOKEN")
    with pytest.raises(CannotRun, match="PYPI_API_TOKEN"):
        run(candidate, evidence, "--execute")
    assert not outside.requests


def test_the_uploader_gets_the_token_in_its_environment_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[str], dict[str, str]]] = []

    class Done:
        returncode, stdout, stderr = 0, "", ""

    def fake(command: list[str], *, env: dict[str, str], **_options: object) -> Done:
        calls.append((command, env))
        return Done()

    for name, value in SECRETS.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(publish.subprocess, "run", fake)
    publish.run_uploader(tmp_path / WHEEL, "https://index.example/", tmp_path)
    assert not any(value in " ".join(command) for command, _ in calls for value in SECRETS.values() if len(value) > 2)
    *installs, upload = calls
    assert all("TWINE_PASSWORD" not in env for _, env in installs)
    assert upload[1]["TWINE_PASSWORD"] == "index-secret" and "GH_TOKEN" not in upload[1]
    assert "--require-hashes" in installs[1][0] and str(publish.UPLOADER) in installs[1][0]
    ok = Done()
    ok.returncode = 0
    Done.returncode, Done.stdout = 1, "HTTPError: 403 Forbidden index-secret"
    monkeypatch.setattr(publish.subprocess, "run", lambda command, **_options: Done() if "twine" in command else ok)
    with pytest.raises(CannotRun, match="403 Forbidden") as failed:
        publish.run_uploader(tmp_path / WHEEL, "https://index.example/", tmp_path)
    assert "index-secret" not in str(failed.value)


def test_the_uploader_is_the_hash_pinned_one_of_the_publish_action() -> None:
    root = Path(__file__).resolve().parents[2]
    pinned = root / ".github/actions/publish-python-package/twine-requirements.txt"
    assert publish.UPLOADER.read_bytes() == pinned.read_bytes() and b"--hash=sha256:" in pinned.read_bytes()
