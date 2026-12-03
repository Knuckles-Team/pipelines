"""The pinned native scanner contract: core/tools.py, core/versions_gate.py, core/kiss_fork.py."""

from __future__ import annotations

import stat
import subprocess
import sys
from pathlib import Path

import pytest

from pipelines_hooks.core import kiss_fork, tools, versions_gate
from pipelines_hooks.core.errors import SCANNERS_REMEDY, CannotRun, Unavailable


@pytest.fixture(autouse=True)
def _no_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    for tool in tools.PINNED_VERSIONS:
        monkeypatch.delenv(f"{tool.upper()}_BIN", raising=False)


def _script(path: Path, body: str) -> Path:
    path.write_text(f"#!{sys.executable}\nimport sys\n{body}\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


# --- expected_version_line / _executable ------------------------------------------------------


def test_the_pinned_contract_is_one_version_per_scanner() -> None:
    assert tools.PINNED_VERSIONS == {"cccc": "1.6.0", "kiss": "0.4.12", "dupehound": "0.1.2", "jscpd": "5.0.16"}
    assert set(tools._BUILD_PROBES) == {"kiss", "jscpd"}


@pytest.mark.parametrize(
    ("tool", "line"),
    [("cccc", "cccc 1.6.0"), ("kiss", "kiss 0.4.12"), ("dupehound", "dupehound 0.1.2"), ("jscpd", "cpd 5.0.16")],
)
def test_expected_version_line(tool: str, line: str) -> None:
    assert tools.expected_version_line(tool) == line


def test_executable_needs_an_existing_executable_regular_file(tmp_path: Path) -> None:
    runnable = _script(tmp_path / "run", "")
    plain = tmp_path / "plain"
    plain.write_text("x", encoding="utf-8")
    assert tools._executable(runnable) is True
    assert tools._executable(plain) is False
    assert tools._executable(tmp_path) is False
    assert tools._executable(tmp_path / "absent") is False


# --- resolve ----------------------------------------------------------------------------------


def test_the_environment_override_wins_and_expands_the_home_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runnable = _script(tmp_path / "mine", "")
    monkeypatch.setenv("CCCC_BIN", str(runnable))
    assert tools.resolve("cccc") == str(runnable)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CCCC_BIN", "~/mine")
    assert tools.resolve("cccc") == str(runnable)


def test_a_bad_override_cannot_run_and_never_falls_through(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plain = tmp_path / "plain"
    plain.write_text("x", encoding="utf-8")
    monkeypatch.setenv("KISS_BIN", str(plain))
    with pytest.raises(CannotRun, match=r"^\$KISS_BIN is not an executable file: .*plain$"):
        tools.resolve("kiss")


def test_fixed_prefixes_are_searched_in_order_before_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tools.Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(tools.shutil, "which", lambda _name: "/on/path/cccc")
    local, system, cargo = tmp_path / ".local/bin/cccc", Path("/usr/local/bin/cccc"), tmp_path / ".cargo/bin/cccc"
    present: set[Path] = set()
    monkeypatch.setattr(tools, "_executable", lambda candidate: candidate in present)
    assert tools.resolve("cccc") == "/on/path/cccc"
    present.add(cargo)
    assert tools.resolve("cccc") == str(cargo)
    present.add(system)
    assert tools.resolve("cccc") == str(system)
    present.add(local)
    assert tools.resolve("cccc") == str(local)


def test_path_is_the_last_resort(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tools, "_executable", lambda _candidate: False)
    monkeypatch.setattr(tools.shutil, "which", lambda name: f"/on/path/{name}")
    assert tools.resolve("dupehound") == "/on/path/dupehound"


def test_a_missing_scanner_is_unavailable_with_the_scanner_remedy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tools, "_executable", lambda _candidate: False)
    monkeypatch.setattr(tools.shutil, "which", lambda _name: None)
    with pytest.raises(Unavailable) as caught:
        tools.resolve("jscpd")
    assert (
        str(caught.value) == "jscpd is not installed; install the pinned 5.0.16 binary (hooks never install scanners)"
    )
    assert caught.value.remedy == SCANNERS_REMEDY


# --- verified ---------------------------------------------------------------------------------


def _fake_tool(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tool: str, body: str) -> Path:
    runnable = _script(tmp_path / tool, body)
    monkeypatch.setenv(f"{tool.upper()}_BIN", str(runnable))
    return runnable


def test_verified_returns_the_binary_that_prints_exactly_the_pinned_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runnable = _fake_tool(tmp_path, monkeypatch, "cccc", "print('cccc 1.6.0')")
    assert tools.verified("cccc") == str(runnable)


@pytest.mark.parametrize("printed", ["cccc 1.6.1", "cccc 1.6.0 extra", "", "cccc"])
def test_verified_refuses_version_drift_and_quotes_both_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, printed: str
) -> None:
    _fake_tool(tmp_path, monkeypatch, "cccc", f"print({printed!r})")
    with pytest.raises(CannotRun) as caught:
        tools.verified("cccc")
    assert str(caught.value) == f"cccc version drift: expected 'cccc 1.6.0', got {printed!r}"


def test_verified_refuses_a_failing_version_command_even_with_the_right_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_tool(tmp_path, monkeypatch, "cccc", "print('cccc 1.6.0')\nsys.exit(3)")
    with pytest.raises(CannotRun, match="cccc version drift"):
        tools.verified("cccc")


def test_verified_ignores_surrounding_whitespace_in_the_version_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runnable = _fake_tool(tmp_path, monkeypatch, "cccc", "print('  cccc 1.6.0  ')")
    assert tools.verified("cccc") == str(runnable)


@pytest.mark.parametrize("failure", [OSError("boom"), subprocess.TimeoutExpired("x", 1)])
def test_verified_reports_a_process_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: Exception
) -> None:
    runnable = _fake_tool(tmp_path, monkeypatch, "cccc", "print('cccc 1.6.0')")

    def explode(*_a: object, **_k: object) -> None:
        raise failure

    monkeypatch.setattr(tools.subprocess, "run", explode)
    with pytest.raises(CannotRun, match=f"^could not run {runnable} --version: "):
        tools.verified("cccc")


def test_verified_runs_the_version_command_without_ambient_git_variables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, object] = {}
    runnable = _fake_tool(tmp_path, monkeypatch, "cccc", "")

    def fake(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen.update(kwargs, command=command)
        return subprocess.CompletedProcess(command, 0, stdout="cccc 1.6.0\n", stderr="")

    monkeypatch.setenv("GIT_DIR", "/ambient")
    monkeypatch.setattr(tools.subprocess, "run", fake)
    assert tools.verified("cccc") == str(runnable)
    assert seen["command"] == [str(runnable), "--version"]
    assert seen["capture_output"] is True
    assert seen["text"] is True
    assert seen["check"] is False
    assert seen["timeout"] == 30
    assert "GIT_DIR" not in seen["env"]  # type: ignore[operator]


def test_verified_with_no_stdout_is_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _fake_tool(tmp_path, monkeypatch, "cccc", "")
    monkeypatch.setattr(
        tools.subprocess, "run", lambda *_a, **_k: subprocess.CompletedProcess([], 0, stdout=None, stderr="")
    )
    with pytest.raises(CannotRun, match="got ''"):
        tools.verified("cccc")


def test_a_fork_build_scanner_is_probed_after_its_version_and_others_are_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    probed: list[tuple[str, str]] = []
    for tool in ("kiss", "jscpd"):
        monkeypatch.setitem(tools._BUILD_PROBES, tool, lambda exe, tool=tool: probed.append((tool, exe)))
    kiss = _fake_tool(tmp_path, monkeypatch, "kiss", "print('kiss 0.4.12')")
    jscpd = _fake_tool(tmp_path, monkeypatch, "jscpd", "print('cpd 5.0.16')")
    cccc = _fake_tool(tmp_path, monkeypatch, "cccc", "print('cccc 1.6.0')")
    dupehound = _fake_tool(tmp_path, monkeypatch, "dupehound", "print('dupehound 0.1.2')")
    for runnable, tool in ((cccc, "cccc"), (dupehound, "dupehound"), (kiss, "kiss"), (jscpd, "jscpd")):
        assert tools.verified(tool) == str(runnable)
    assert probed == [("kiss", str(kiss)), ("jscpd", str(jscpd))]


def test_a_failing_build_probe_propagates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(_exe: str) -> None:
        raise CannotRun("not the fork")

    monkeypatch.setitem(tools._BUILD_PROBES, "kiss", refuse)
    _fake_tool(tmp_path, monkeypatch, "kiss", "print('kiss 0.4.12')")
    with pytest.raises(CannotRun, match="not the fork"):
        tools.verified("kiss")


def test_the_probe_is_not_reached_on_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    called: list[str] = []
    monkeypatch.setitem(tools._BUILD_PROBES, "kiss", called.append)
    _fake_tool(tmp_path, monkeypatch, "kiss", "print('kiss 9.9.9')")
    with pytest.raises(CannotRun, match="version drift"):
        tools.verified("kiss")
    assert called == []


# --- versions_gate ----------------------------------------------------------------------------


def test_the_versions_gate_checks_every_pinned_tool_in_sorted_order(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(versions_gate, "verified", lambda tool: f"/bin/{tool}")
    assert versions_gate.main([]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "scanner-versions: cccc 1.6.0 at /bin/cccc",
        "scanner-versions: dupehound 0.1.2 at /bin/dupehound",
        "scanner-versions: cpd 5.0.16 at /bin/jscpd",
        "scanner-versions: kiss 0.4.12 at /bin/kiss",
    ]


def test_the_versions_gate_checks_only_the_named_tools(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(versions_gate, "verified", lambda tool: f"/bin/{tool}")
    assert versions_gate.main(["kiss", "cccc"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "scanner-versions: kiss 0.4.12 at /bin/kiss",
        "scanner-versions: cccc 1.6.0 at /bin/cccc",
    ]


def test_the_versions_gate_refuses_an_unpinned_tool_name() -> None:
    with pytest.raises(SystemExit) as caught:
        versions_gate.main(["nope"])
    assert caught.value.code == 2


def test_the_versions_gate_lets_drift_propagate(monkeypatch: pytest.MonkeyPatch) -> None:
    def drift(_tool: str) -> str:
        raise CannotRun("drift")

    monkeypatch.setattr(versions_gate, "verified", drift)
    with pytest.raises(CannotRun, match="drift"):
        versions_gate.main(["cccc"])


# --- kiss_fork --------------------------------------------------------------------------------

FORK_OK = (
    "import os\n"
    "need = ['Cargo.toml', 'src/lib.rs', 'src/a.rs', 'src/a/tests/helper.rs']\n"
    "missing = [n for n in need if not os.path.isfile(n)]\n"
    "if missing or sys.argv[1:] != ['check', '--lang', 'rust', '.']:\n"
    "    print('probe not laid out as expected', missing, sys.argv[1:]); sys.exit(9)\n"
)


def test_the_probe_crate_is_the_four_files_with_the_inline_module(tmp_path: Path) -> None:
    kiss_fork._write_probe(tmp_path)
    assert sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()) == [
        "Cargo.toml",
        "src/a.rs",
        "src/a/tests/helper.rs",
        "src/lib.rs",
    ]
    assert "mod tests {\n    mod helper;\n}" in (tmp_path / "src/a.rs").read_text(encoding="utf-8")
    assert 'edition = "2024"' in (tmp_path / "Cargo.toml").read_text(encoding="utf-8")


def test_the_fork_build_resolves_the_probe_and_is_accepted(tmp_path: Path) -> None:
    kiss_fork.require_fork_build(str(_script(tmp_path / "kiss", FORK_OK)))


@pytest.mark.parametrize(
    "body",
    [
        "print('analyzed cleanly'); sys.exit(1)",
        "print('error: missing module helper'); sys.exit(0)",
        "print('fine', file=sys.stderr); print('error: missing module helper', file=sys.stderr); sys.exit(0)",
    ],
)
def test_a_build_that_fails_or_cannot_resolve_inline_modules_is_not_the_fork(tmp_path: Path, body: str) -> None:
    runnable = _script(tmp_path / "kiss", body)
    with pytest.raises(CannotRun) as caught:
        kiss_fork.require_fork_build(str(runnable))
    message = str(caught.value)
    assert message.startswith(
        f"{runnable} is not the pinned kiss fork build ({kiss_fork.KISS_FORK_GIT} @ {kiss_fork.KISS_FORK_REV}): "
    )
    assert "the inline-module probe failed with exit" in message


def test_the_refusal_reports_the_exit_status_and_the_tail_of_both_streams(tmp_path: Path) -> None:
    runnable = _script(
        tmp_path / "kiss",
        "print('X' * 400 + 'STDOUT-END'); print('STDERR-END', file=sys.stderr); sys.exit(4)",
    )
    with pytest.raises(CannotRun) as caught:
        kiss_fork.require_fork_build(str(runnable))
    tail = str(caught.value).split("exit 4: ", 1)[1]
    assert len(tail) == 300
    assert tail.endswith("STDOUT-END\nSTDERR-END") or tail.endswith("STDOUT-ENDSTDERR-END")
    assert "X" in tail


def test_silent_failure_is_still_a_refusal(tmp_path: Path) -> None:
    with pytest.raises(CannotRun, match="failed with exit 5: $"):
        kiss_fork.require_fork_build(str(_script(tmp_path / "kiss", "sys.exit(5)")))


def test_an_executable_that_cannot_start_is_reported(tmp_path: Path) -> None:
    with pytest.raises(CannotRun, match="^could not run the kiss fork probe with .*absent"):
        kiss_fork.require_fork_build(str(tmp_path / "absent"))


def test_a_timeout_is_reported(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def slow(*_a: object, **_k: object) -> None:
        raise subprocess.TimeoutExpired("kiss", 60)

    monkeypatch.setattr(kiss_fork.subprocess, "run", slow)
    with pytest.raises(CannotRun, match="could not run the kiss fork probe"):
        kiss_fork.require_fork_build("kiss")


def test_the_probe_runs_in_its_crate_without_ambient_git_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        seen.update(kwargs, command=command)
        return subprocess.CompletedProcess(command, 0, stdout=None, stderr=None)

    monkeypatch.setenv("GIT_DIR", "/ambient")
    monkeypatch.setattr(kiss_fork.subprocess, "run", fake)
    kiss_fork.require_fork_build("kiss")
    assert seen["command"] == ["kiss", "check", "--lang", "rust", "."]
    assert seen["capture_output"] is True
    assert seen["text"] is True
    assert seen["check"] is False
    assert seen["timeout"] == 60
    assert "GIT_DIR" not in seen["env"]  # type: ignore[operator]
    assert Path(str(seen["cwd"])).name.startswith("kiss-fork-probe-")
    assert not Path(str(seen["cwd"])).exists()


def test_a_missing_module_message_on_stdout_alone_is_enough(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        kiss_fork.subprocess,
        "run",
        lambda *_a, **_k: subprocess.CompletedProcess([], 0, stdout="missing module helper", stderr=None),
    )
    with pytest.raises(CannotRun):
        kiss_fork.require_fork_build("kiss")
    monkeypatch.setattr(
        kiss_fork.subprocess,
        "run",
        lambda *_a, **_k: subprocess.CompletedProcess([], 0, stdout=None, stderr="missing module helper"),
    )
    with pytest.raises(CannotRun):
        kiss_fork.require_fork_build("kiss")
