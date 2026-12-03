"""Pinned jscpd identity and offline build verification: pipelines_hooks/core/jscpd_build.py."""

from __future__ import annotations

import hashlib
import json
import platform
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from pipelines_hooks.core import jscpd_build as jb
from pipelines_hooks.core.errors import CannotRun

# A stand-in scanner: reports a markdown duplicate when its two probe files are identical.
FAKE_SCANNER = f"""#!{sys.executable}
import json, sys
from pathlib import Path
if sys.argv[1:] == ["--version"]:
    print("cpd 5.0.16")
    sys.exit(0)
source = Path(sys.argv[1])
output = Path(sys.argv[sys.argv.index("--output") + 1])
a, b = (source / "a.md").read_text(), (source / "b.md").read_text()
output.mkdir(parents=True)
duplicates = [{{"format": "markdown"}}] if a == b else []
(output / "jscpd-report.json").write_text(json.dumps({{"duplicates": duplicates}}))
"""


def _executable(tmp_path: Path, text: str = FAKE_SCANNER, name: str = "jscpd-fake") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def _receipt(executable: Path, **override: object) -> dict[str, object]:
    receipt: dict[str, object] = {
        "identity": jb.build_identity(),
        "binary_sha256": jb.sha256(executable),
        "compiler": f"rustc {jb.RUST_TOOLCHAIN} (abcdef 2026-01-01)",
    }
    receipt.update(override)
    executable.with_suffix(".provenance.json").write_text(json.dumps(receipt), encoding="utf-8")
    return receipt


# --- identity ---------------------------------------------------------------------------------


def test_sha256_matches_hashlib_for_empty_and_large_files(tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.write_bytes(b"")
    big = tmp_path / "big"
    big.write_bytes(b"abc" * 100_000)
    assert jb.sha256(empty) == hashlib.sha256(b"").hexdigest()
    assert jb.sha256(big) == hashlib.sha256(b"abc" * 100_000).hexdigest()


def test_the_build_identity_names_every_build_input() -> None:
    assert jb.build_identity() == {
        "source_commit": jb.SOURCE_COMMIT,
        "source_tree": jb.SOURCE_TREE,
        "patched_tree": jb.PATCHED_TREE,
        "archive_sha256": jb.ARCHIVE_SHA256,
        "patch_sha256": jb.PATCH_SHA256,
        "lock_sha256": jb.LOCK_SHA256,
        "rust_toolchain": jb.RUST_TOOLCHAIN,
        "profile": "debug",
        "os": platform.system(),
        "architecture": platform.machine(),
    }
    assert jb.ARCHIVE_URL.endswith(f"/tar.gz/{jb.SOURCE_COMMIT}")


def test_the_cache_key_is_a_stable_digest_of_the_identity_and_follows_it(monkeypatch: pytest.MonkeyPatch) -> None:
    key = jb.cache_key()
    assert key == hashlib.sha256(json.dumps(jb.build_identity(), sort_keys=True).encode()).hexdigest()
    assert jb.cache_key() == key
    monkeypatch.setattr(jb, "RUST_TOOLCHAIN", "9.9.9")
    assert jb.cache_key() != key


# --- receipts ---------------------------------------------------------------------------------


def test_a_matching_receipt_is_accepted_and_returned(tmp_path: Path) -> None:
    executable = _executable(tmp_path)
    receipt = _receipt(executable)
    assert jb.verify_receipt(executable) == receipt


@pytest.mark.parametrize(
    ("override", "reason"),
    [
        ({"identity": {"source_commit": "other"}}, "source/toolchain/platform identity mismatch"),
        ({"identity": None}, "source/toolchain/platform identity mismatch"),
        ({"binary_sha256": "0" * 64}, "executable checksum mismatch"),
        ({"binary_sha256": None}, "executable checksum mismatch"),
        ({"compiler": "rustc 1.0.0 (x)"}, "compiler identity mismatch"),
        ({"compiler": f"rustc {jb.RUST_TOOLCHAIN}"}, "compiler identity mismatch"),
        ({"compiler": f"rustc {jb.RUST_TOOLCHAIN}1 (x)"}, "compiler identity mismatch"),
        ({"compiler": f"cargo {jb.RUST_TOOLCHAIN} (x)"}, "compiler identity mismatch"),
        ({"compiler": ""}, "compiler identity mismatch"),
    ],
)
def test_a_receipt_that_disagrees_with_the_build_is_rejected(
    tmp_path: Path, override: dict[str, object], reason: str
) -> None:
    executable = _executable(tmp_path)
    _receipt(executable, **override)
    with pytest.raises(CannotRun) as caught:
        jb.verify_receipt(executable)
    assert str(caught.value) == f"jscpd provenance rejected for {executable}: {reason}"


def test_a_missing_compiler_entry_is_rejected(tmp_path: Path) -> None:
    executable = _executable(tmp_path)
    receipt = _receipt(executable)
    del receipt["compiler"]
    executable.with_suffix(".provenance.json").write_text(json.dumps(receipt), encoding="utf-8")
    with pytest.raises(CannotRun, match="compiler identity mismatch"):
        jb.verify_receipt(executable)


def test_a_mutated_executable_no_longer_matches_its_receipt(tmp_path: Path) -> None:
    executable = _executable(tmp_path)
    _receipt(executable)
    executable.write_text(FAKE_SCANNER + "# tampered\n", encoding="utf-8")
    with pytest.raises(CannotRun, match="executable checksum mismatch"):
        jb.verify_receipt(executable)


@pytest.mark.parametrize("text", ["", "{not json", "[]", "3", '"text"'])
def test_an_unreadable_or_non_object_receipt_is_rejected(tmp_path: Path, text: str) -> None:
    executable = _executable(tmp_path)
    executable.with_suffix(".provenance.json").write_text(text, encoding="utf-8")
    with pytest.raises(CannotRun, match="^jscpd provenance rejected for "):
        jb.verify_receipt(executable)


def test_a_missing_receipt_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(CannotRun, match="jscpd provenance rejected"):
        jb.verify_receipt(_executable(tmp_path))


def test_a_non_text_compiler_is_rejected(tmp_path: Path) -> None:
    executable = _executable(tmp_path)
    _receipt(executable, compiler=7)
    with pytest.raises(CannotRun, match="jscpd provenance rejected"):
        jb.verify_receipt(executable)


# --- _scan ------------------------------------------------------------------------------------


def test_scan_writes_the_files_runs_the_scanner_and_returns_its_duplicates(tmp_path: Path) -> None:
    executable = _executable(tmp_path)
    root = tmp_path / "scan"
    root.mkdir()
    assert jb._scan(str(executable), root, {"a.md": "same\n", "b.md": "same\n"}) == [{"format": "markdown"}]
    assert (root / "source" / "a.md").read_text(encoding="utf-8") == "same\n"
    other = tmp_path / "scan2"
    other.mkdir()
    assert jb._scan(str(executable), other, {"a.md": "one\n", "b.md": "two\n"}) == []


def test_scan_invokes_the_scanner_with_the_pinned_arguments(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen.update(kwargs, command=command)
        output = Path(command[command.index("--output") + 1])
        output.mkdir()
        (output / "jscpd-report.json").write_text('{"duplicates": []}', encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setenv("GIT_DIR", "/ambient")
    monkeypatch.setattr(jb.subprocess, "run", fake)
    assert jb._scan("scanner", tmp_path, {"a.md": "x"}) == []
    assert seen["command"] == [
        "scanner",
        str(tmp_path / "source"),
        "--workers",
        "1",
        "--min-tokens",
        "50",
        "--min-lines",
        "5",
        "--mode",
        "mild",
        "--format",
        "markdown",
        "--reporters",
        "json",
        "--output",
        str(tmp_path / "report"),
    ]
    assert seen["capture_output"] is True
    assert seen["text"] is True
    assert seen["check"] is False
    assert seen["timeout"] == 30
    assert "GIT_DIR" not in seen["env"]  # type: ignore[operator]


def test_scan_refuses_a_nonzero_exit(tmp_path: Path) -> None:
    executable = _executable(tmp_path, f"#!{sys.executable}\nimport sys\nsys.exit(7)\n")
    with pytest.raises(ValueError, match="^probe exited 7$"):
        jb._scan(str(executable), tmp_path, {"a.md": "x"})


@pytest.mark.parametrize("report", ['{"duplicates": "none"}', "{}", '{"duplicates": null}', '{"duplicates": {}}'])
def test_scan_refuses_a_report_without_a_duplicates_list(tmp_path: Path, report: str) -> None:
    body = (
        f"#!{sys.executable}\nimport sys\nfrom pathlib import Path\n"
        "out = Path(sys.argv[sys.argv.index('--output') + 1]); out.mkdir()\n"
        f"(out / 'jscpd-report.json').write_text({report!r})\n"
    )
    executable = _executable(tmp_path, body)
    with pytest.raises(TypeError, match="probe report lacks duplicates"):
        jb._scan(str(executable), tmp_path, {"a.md": "x"})


# --- probes and the full verification ---------------------------------------------------------


def test_the_probes_hold_for_a_scanner_that_ignores_code_fences_but_flags_prose(tmp_path: Path) -> None:
    jb._verify_probes(str(_executable(tmp_path)))


def test_the_probes_send_two_negative_files_and_two_identical_positive_prose_files(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[dict[str, str]] = []

    def scan(_exe: str, root: Path, files: dict[str, str]) -> list[dict]:
        calls.append(files)
        assert root.is_dir()
        return [] if len(calls) == 1 else [{"format": "markdown"}]

    monkeypatch.setattr(jb, "_scan", scan)
    jb._verify_probes("exe")
    negative, positive = calls
    assert sorted(negative) == ["a.md", "b.md"] == sorted(positive)
    assert negative["a.md"].startswith("Read docs/*.md\n\n```text\n")
    assert negative["b.md"].startswith("Read other/*.rst\n\n```text\n")
    assert negative["a.md"] != negative["b.md"]
    assert positive["a.md"] == positive["b.md"]
    assert positive["a.md"].count("\n") == 7
    assert positive["a.md"].startswith("Chapter 0 explains operational requirements for docs/*.md")


@pytest.mark.parametrize(
    "results",
    [
        ([{"format": "markdown"}], [{"format": "markdown"}]),
        ([{"format": "markdown"}], []),
        ([], []),
        ([], [{"format": "python"}]),
        ([], [{}]),
        ([{"format": "text"}], [{"format": "text"}]),
    ],
)
def test_the_probes_refuse_any_other_outcome(monkeypatch: pytest.MonkeyPatch, results: tuple[list, list]) -> None:
    answers = iter(results)
    monkeypatch.setattr(jb, "_scan", lambda *_a: next(answers))
    with pytest.raises(ValueError, match="Markdown false-positive/true-positive contract failed"):
        jb._verify_probes("exe")


def test_a_second_duplicate_format_alone_does_not_satisfy_the_positive_probe(monkeypatch: pytest.MonkeyPatch) -> None:
    answers = iter([[], [{"format": "python"}, {"format": "markdown"}]])
    monkeypatch.setattr(jb, "_scan", lambda *_a: next(answers))
    jb._verify_probes("exe")


def test_a_corrected_build_with_matching_receipt_version_and_probes_is_accepted(tmp_path: Path) -> None:
    executable = _executable(tmp_path)
    _receipt(executable)
    jb.require_corrected_build(str(executable))


def test_the_executable_is_resolved_before_its_receipt_is_read(tmp_path: Path) -> None:
    executable = _executable(tmp_path, name="real-jscpd")
    _receipt(executable)
    link = tmp_path / "link-to-jscpd"
    link.symlink_to(executable)
    jb.require_corrected_build(str(link))


def test_a_bad_receipt_stops_before_the_scanner_runs(tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    executable = _executable(tmp_path, f"#!{sys.executable}\nopen({str(marker)!r}, 'w').close()\n")
    with pytest.raises(CannotRun, match="provenance rejected"):
        jb.require_corrected_build(str(executable))
    assert not marker.exists()


@pytest.mark.parametrize(
    "body",
    [
        "print('cpd 5.0.17')",
        "print('cpd 5.0.16 extra')",
        "print('cpd 5.0.16'); sys.exit(1)",
        "sys.exit(0)",
    ],
)
def test_a_wrong_scanner_version_is_refused(tmp_path: Path, body: str) -> None:
    executable = _executable(tmp_path, f"#!{sys.executable}\nimport sys\n{body}\n")
    _receipt(executable)
    with pytest.raises(CannotRun, match="^jscpd version verification failed: scanner version mismatch$"):
        jb.require_corrected_build(str(executable))


def test_a_version_command_that_cannot_run_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    executable = _executable(tmp_path)
    _receipt(executable)

    def explode(*_a: object, **_k: object) -> None:
        raise subprocess.TimeoutExpired("x", 30)

    monkeypatch.setattr(jb.subprocess, "run", explode)
    with pytest.raises(CannotRun, match="jscpd version verification failed: "):
        jb.require_corrected_build(str(executable))


def test_the_version_command_is_run_without_ambient_git_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = _executable(tmp_path)
    _receipt(executable)
    seen: dict[str, object] = {}

    def fake(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen.update(kwargs, command=command)
        return subprocess.CompletedProcess(command, 0, stdout="cpd 5.0.16\n", stderr="")

    monkeypatch.setenv("GIT_DIR", "/ambient")
    monkeypatch.setattr(jb.subprocess, "run", fake)
    monkeypatch.setattr(jb, "_verify_probes", lambda _exe: None)
    jb.require_corrected_build(str(executable))
    assert seen["command"] == [str(executable.resolve()), "--version"]
    assert seen["capture_output"] is True
    assert seen["text"] is True
    assert seen["check"] is False
    assert seen["timeout"] == 30
    assert "GIT_DIR" not in seen["env"]  # type: ignore[operator]


@pytest.mark.parametrize("failure", [OSError("x"), ValueError("x"), TypeError("x"), subprocess.TimeoutExpired("x", 1)])
def test_a_failing_probe_is_reported_as_a_corrected_build_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: Exception
) -> None:
    executable = _executable(tmp_path)
    _receipt(executable)

    def refuse(_exe: str) -> None:
        raise failure

    monkeypatch.setattr(jb, "_verify_probes", refuse)
    with pytest.raises(CannotRun, match="^jscpd corrected-build probe failed: "):
        jb.require_corrected_build(str(executable))


def test_a_scanner_that_flags_the_negative_probe_is_not_a_corrected_build(tmp_path: Path) -> None:
    flagging = FAKE_SCANNER.replace("if a == b else []", "if True else []")
    executable = _executable(tmp_path, flagging)
    _receipt(executable)
    with pytest.raises(
        CannotRun, match="corrected-build probe failed: Markdown false-positive/true-positive contract failed"
    ):
        jb.require_corrected_build(str(executable))
