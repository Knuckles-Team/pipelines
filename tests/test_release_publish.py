"""release-publish: nothing is uploaded unless the evidence vouches for every file; the token is only ever in memory."""

from __future__ import annotations

import hashlib
import json
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from pipelines_hooks.release import candidate_machine as machine
from pipelines_hooks.release import publish

pytestmark = pytest.mark.spec("PIPE-RELEASE-R029.6")

COMMIT = "c" * 40
SECRET = "pypi-AgENdGVzdC10b2tlbi1ub3QtcmVhbA"  # sanitizer:ignore - synthetic fixture, not a credential


def _wheel(path: Path, name: str, version: str) -> None:
    dist = name.replace("-", "_")
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(f"{dist}/__init__.py", "")
        archive.writestr(
            f"{dist}-{version}.dist-info/METADATA",
            f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\nSummary: t\n",
        )
        archive.writestr(
            f"{dist}-{version}.dist-info/WHEEL",
            "Wheel-Version: 1.0\nGenerator: t\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        )
        archive.writestr(f"{dist}-{version}.dist-info/RECORD", "")


class _Index(BaseHTTPRequestHandler):
    received: list[tuple[str, str | None, bytes]] = []

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers["Content-Length"]))
        _Index.received.append((self.path, self.headers.get("Authorization"), body))
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass


class _Bao(BaseHTTPRequestHandler):
    seen: list[tuple[str, str, str | None]] = []
    allow = True

    def _reply(self, code, document):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(json.dumps(document).encode())

    def do_POST(self):  # noqa: N802
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        _Bao.seen.append(("POST", self.path, self.headers.get("X-Vault-Token")))
        if self.path.endswith("sys/capabilities-self"):
            path = json.loads(body)["paths"][0]
            return self._reply(200, {"capabilities": ["read"] if path == "apps/data/ci/pypi" else ["deny"]})
        if self.path.endswith("auth/kubernetes/login"):
            ok = _Bao.allow and json.loads(body)["role"] == "release-publish"
            self._reply(200 if ok else 403, {"auth": {"client_token": "session-1"}} if ok else {"errors": ["denied"]})
        else:
            self._reply(200, {})

    def do_GET(self):  # noqa: N802
        _Bao.seen.append(("GET", self.path, self.headers.get("X-Vault-Token")))
        ok = self.headers.get("X-Vault-Token") == "session-1" and self.path.endswith("apps/data/ci/pypi")
        self._reply(200 if ok else 403, {"data": {"data": {"PYPI_API_TOKEN": SECRET}}} if ok else {})

    def log_message(self, *args):
        pass


def _serve(handler):
    server = HTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


@pytest.fixture
def index():
    _Index.received = []
    server, url = _serve(_Index)
    yield url + "/legacy/"
    server.shutdown()


@pytest.fixture
def bao():
    _Bao.seen, _Bao.allow = [], True
    server, url = _serve(_Bao)
    yield url
    server.shutdown()


@pytest.fixture
def candidate_dir(tmp_path: Path):
    files = [tmp_path / "alpha-1.0.0-py3-none-any.whl", tmp_path / "beta-2.0.0-py3-none-any.whl"]
    _wheel(files[0], "alpha", "1.0.0")
    _wheel(files[1], "beta", "2.0.0")
    manifest = [
        {
            "name": f.name.split("-")[0],
            "version": f.name.split("-")[1],
            "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
            "commit": COMMIT,
        }
        for f in files
    ]
    evidence = {
        "schema": 1,
        "passed": True,
        "manifest": manifest,
        "image": {"digest": "sha256:" + "1" * 64},
        "checks": [{"name": "k", "passed": True}],
    }
    (tmp_path / "evidence.json").write_text(json.dumps(evidence))
    return tmp_path


def _record(directory: Path, state: str = "SIGNED_OFF") -> Path:
    """The candidate record of the fixture's evidence, moved through the machine to ``state``."""
    evidence = json.loads((directory / "evidence.json").read_text())
    record = machine.seal("c1", COMMIT, evidence["manifest"], [])
    steps = ["start_smoke", "record_evidence_pass", "sign_off"]
    preflight = {
        "schema": 1,
        "lock_checked": True,
        "lock_extra": [],
        "rows": [{**r, "clean": True, "rebuilt": True, "source": True, "in_lock": True} for r in evidence["manifest"]],
    }
    for event in steps[: ["BUILT", "SMOKING", "EVIDENCED", "SIGNED_OFF"].index(state)]:
        record = machine.transition(
            record, event, evidence=preflight if event == "start_smoke" else evidence, signer="the owner"
        )
    path = directory / "release-state.json"
    machine.save(path, record)
    return path


def _run(directory, index_url, *extra):
    return publish.main(
        [
            "--evidence",
            str(directory / "evidence.json"),
            "--commit",
            COMMIT,
            "--dir",
            str(directory),
            "--index-url",
            index_url,
            *extra,
        ]
    )


def test_a_dry_run_uploads_every_listed_file_and_never_contacts_openbao(candidate_dir, index, capsys):
    assert _run(candidate_dir, index, "--dry-run", "--bao-address", "http://127.0.0.1:9") == 0
    names = {name for _, _, body in _Index.received for name in ("alpha-1.0.0", "beta-2.0.0") if name.encode() in body}
    assert names == {"alpha-1.0.0", "beta-2.0.0"}
    assert "dry run: 2 file(s)" in capsys.readouterr().out


def test_the_bytes_the_index_receives_are_the_bytes_the_evidence_lists(candidate_dir, index):
    _run(candidate_dir, index, "--dry-run")
    for wheel in candidate_dir.glob("*.whl"):
        digest = hashlib.sha256(wheel.read_bytes()).hexdigest().encode()
        assert any(digest in body for _, _, body in _Index.received)


def test_a_dry_run_against_the_real_index_is_refused(candidate_dir, capsys):
    assert _run(candidate_dir, publish.DEFAULT_INDEX, "--dry-run") == 2


@pytest.mark.parametrize("fault", ["changed", "extra", "missing", "failed", "wrong-commit"])
def test_nothing_is_uploaded_unless_the_evidence_vouches_for_every_file(candidate_dir, index, bao, fault, capsys):
    record = _record(candidate_dir)
    evidence = json.loads((candidate_dir / "evidence.json").read_text())
    if fault == "changed":
        (candidate_dir / "alpha-1.0.0-py3-none-any.whl").write_bytes(b"other")
    elif fault == "extra":
        _wheel(candidate_dir / "gamma-3.0.0-py3-none-any.whl", "gamma", "3.0.0")
    elif fault == "missing":
        (candidate_dir / "beta-2.0.0-py3-none-any.whl").unlink()
    elif fault == "failed":
        evidence["passed"] = False
        (candidate_dir / "evidence.json").write_text(json.dumps(evidence))
    else:
        evidence["manifest"][0]["commit"] = "d" * 40
        (candidate_dir / "evidence.json").write_text(json.dumps(evidence))
    assert _run(candidate_dir, index, "--bao-address", bao, "--record", str(record)) == 1
    assert "REFUSED" in capsys.readouterr().out
    assert _Index.received == [] and _Bao.seen == []  # no credential is even requested


def test_the_token_is_read_with_a_login_that_is_revoked_and_used_only_as_the_upload_credential(
    candidate_dir, index, bao, tmp_path
):
    jwt = tmp_path / "jwt"
    jwt.write_text("service-account-jwt")
    token = publish.fetch_token(bao, "release-publish", "ci/pypi", "PYPI_API_TOKEN", jwt)
    assert token == SECRET
    assert [call[:2] for call in _Bao.seen] == [
        ("POST", "/v1/auth/kubernetes/login"),
        ("GET", "/v1/apps/data/ci/pypi"),
        ("POST", "/v1/auth/token/revoke-self"),
    ]
    publish.upload(sorted(candidate_dir.glob("*.whl")), index, token)
    assert all(auth and auth.startswith("Basic ") for _, auth, _ in _Index.received)


def test_a_refused_login_leaves_no_token_and_no_upload(candidate_dir, index, bao, tmp_path, monkeypatch, capsys):
    _Bao.allow = False
    jwt = tmp_path / "jwt"
    jwt.write_text("x")
    monkeypatch.setattr(publish, "SERVICE_ACCOUNT_TOKEN", jwt)
    with pytest.raises(publish.PublishError) as raised:
        publish.fetch_token(bao, "release-publish", "ci/pypi", "PYPI_API_TOKEN", jwt)
    assert SECRET not in str(raised.value) and "HTTPError" in str(raised.value)
    assert _Index.received == []


def test_a_host_without_the_service_account_cannot_get_the_token(tmp_path):
    with pytest.raises(publish.PublishError, match="only runs in its cluster Job"):
        publish.fetch_token("http://127.0.0.1:9", "release-publish", "ci/pypi", "K", tmp_path / "absent")


def test_the_token_never_reaches_an_output_a_file_or_the_environment(
    candidate_dir, index, bao, tmp_path, monkeypatch, capsys
):
    import os

    jwt = tmp_path / "jwt"
    jwt.write_text("x")
    monkeypatch.setattr(publish, "SERVICE_ACCOUNT_TOKEN", jwt)
    original = publish.fetch_token
    monkeypatch.setattr(publish, "fetch_token", lambda a, r, p, k: original(a, r, p, k, jwt))
    record = _record(candidate_dir)
    assert _run(candidate_dir, index, "--bao-address", bao, "--record", str(record)) == 0
    document = json.loads(record.read_text())
    assert document["state"] == "PUBLISHED"
    assert [h["event"] for h in document["history"][-2:]] == ["begin_publish", "confirm_published"]
    out = capsys.readouterr()
    assert SECRET not in out.out + out.err
    assert SECRET not in "".join(os.environ.values())
    assert not any(
        SECRET in f.read_text(errors="ignore")
        for f in candidate_dir.iterdir()
        if f.is_file() and f.suffix not in (".whl",)
    )
    assert any(auth for _, auth, _ in _Index.received)


def test_a_publication_that_is_not_signed_off_is_refused_and_the_record_is_untouched(candidate_dir, index, bao, capsys):
    path = _record(candidate_dir, "EVIDENCED")
    assert _run(candidate_dir, index, "--bao-address", bao, "--record", str(path)) == 1
    assert "ILLEGAL_TRANSITION" in capsys.readouterr().out
    assert json.loads(path.read_text())["state"] == "EVIDENCED" and _Index.received == [] and _Bao.seen == []


def test_a_signed_off_candidate_whose_bytes_changed_stays_signed_off_and_uploads_nothing(
    candidate_dir, index, bao, capsys
):
    path = _record(candidate_dir)
    (candidate_dir / "alpha-1.0.0-py3-none-any.whl").write_bytes(b"other")
    assert _run(candidate_dir, index, "--bao-address", bao, "--record", str(path)) == 1
    assert json.loads(path.read_text())["state"] == "SIGNED_OFF"
    assert "NOT_TESTED_BYTES" in capsys.readouterr().out and _Index.received == [] and _Bao.seen == []


def test_the_access_check_logs_in_names_what_the_role_may_do_and_reads_no_value(bao, tmp_path, capsys):
    jwt = tmp_path / "jwt"
    jwt.write_text("service-account-jwt")
    capabilities = publish.check_access(bao, "release-publish", "ci/pypi", jwt)
    assert capabilities["apps/data/ci/pypi"] == ["read"]
    assert capabilities["apps/data/npm"] == ["deny"] and capabilities["sys/policies/acl"] == ["deny"]
    assert not any(call[1].endswith("apps/data/ci/pypi") for call in _Bao.seen)  # no value was fetched
    assert _Bao.seen[-1][1].endswith("auth/token/revoke-self")
