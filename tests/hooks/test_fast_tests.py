"""fast-tests: affected tests only, under a hard cap (PIPE-RELEASE-R007)."""

from __future__ import annotations

from pathlib import Path

import pytest

from tests.hooks.conftest import Repo


# spec: PIPE-RELEASE-R007.6
def test_fast_tests_runs_only_the_affected_subset(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    base = repo.commit(
        {
            "pkg/mod_a.py": "VALUE = 1\n",
            "tests/test_a.py": "from pkg import mod_a\n\n\ndef test_a() -> None:\n    assert mod_a.VALUE == 2\n",
            "tests/test_other.py": "def test_other() -> None:\n    raise AssertionError('must not run')\n",
        },
        "baseline",
    )
    repo.commit({"pkg/mod_a.py": "VALUE = 2\n"}, "change")
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg") == 0
    capsys.readouterr()
    repo.commit({"pkg/mod_a.py": "VALUE = 30\n"}, "break it")
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg") == 1


# spec: PIPE-RELEASE-R007.5
def test_fast_tests_reports_no_affected_tests(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    base = repo.commit({"README.md": "x\n", "tests/test_x.py": "def test_x() -> None:\n    assert True\n"}, "baseline")
    repo.commit({"README.md": "y\n"}, "docs")
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg") == 0
    assert "no affected tests" in capsys.readouterr().out


# spec: PIPE-RELEASE-R007.5
def test_fast_tests_reports_full_suite_ownership(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    base = repo.git("rev-parse", "HEAD").strip()
    repo.commit(
        {"pyproject.toml": '[project]\nname = "fixture"\nversion = "0"\n\n# shared config change\n'},
        "config",
    )
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg") == 0
    assert "main CI" in capsys.readouterr().out


# spec: PIPE-RELEASE-R007.4
def test_fast_tests_rejects_a_non_positive_timeout(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    base = repo.commit({"README.md": "x\n"}, "baseline")
    repo.commit({"README.md": "y\n"}, "docs")
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg", "--timeout", "0") == 2
    assert "positive" in capsys.readouterr().err


def test_fast_tests_timeout_fails_the_hook(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    base = repo.commit(
        {
            "pkg/slow.py": "VALUE = 1\n",
            "tests/test_slow.py": "import time\nfrom pkg import slow\n\n\ndef test_slow() -> None:\n    time.sleep(30)\n    assert slow.VALUE\n",
        },
        "baseline",
    )
    repo.commit({"pkg/slow.py": "VALUE = 2\n"}, "change")
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg", "--timeout", "2") == 1
    assert "exceeded 2s" in capsys.readouterr().err


# spec: PIPE-GATES-R065
def test_a_run_with_zero_suites_fails(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    from pipelines_hooks.ci_replica.fast_tests import require_suites

    assert require_suites(["pytest", "-q"], 0, 0) == 1
    assert require_suites(["pytest", "-q"], 5, None) == 1
    base = repo.commit(
        {"pkg/mod.py": "VALUE = 1\n", "tests/test_mod.py": "from pkg import mod\n\nHELPER = mod.VALUE\n"}, "baseline"
    )
    repo.commit({"pkg/mod.py": "VALUE = 2\n"}, "change")
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg") == 1
    assert "no test suites ran" in capsys.readouterr().err


# spec: PIPE-GATES-R065
def test_a_run_with_one_suite_passes() -> None:
    from pipelines_hooks.ci_replica.fast_tests import require_suites

    assert require_suites(["pytest"], 0, 1) == 0
    assert require_suites(["pytest"], 1, 3) == 1
    assert require_suites(["pytest"], 0, None) == 0


# spec: PIPE-GATES-R065
def test_the_failure_names_the_command(capsys: pytest.CaptureFixture[str]) -> None:
    from pipelines_hooks.ci_replica.fast_tests import require_suites

    assert require_suites(["uv", "run", "pytest", "tests/test_x.py"], 0, 0) == 1
    assert "uv run pytest tests/test_x.py" in capsys.readouterr().err


# spec: PIPE-RELEASE-R007.18
def test_fast_tests_deselects_browser_tests_and_runs_the_rest(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    base = repo.commit(
        {
            "pkg/mod_b.py": "VALUE = 1\n",
            "tests/test_b.py": (
                "import pytest\nfrom pkg import mod_b\n\n\n"
                "@pytest.mark.browser\ndef test_slow_browser() -> None:\n    raise AssertionError('browser tests never run here')\n\n\n"
                "def test_fast() -> None:\n    assert mod_b.VALUE >= 1\n"
            ),
        },
        "baseline",
    )
    repo.commit({"pkg/mod_b.py": "VALUE = 2\n"}, "change")
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg") == 0


# spec: PIPE-RELEASE-R007.18
def test_fast_tests_passes_when_only_browser_tests_are_affected(repo: Repo, capsys: pytest.CaptureFixture[str]) -> None:
    base = repo.commit(
        {
            "pkg/mod_c.py": "VALUE = 1\n",
            "tests/test_c.py": (
                "import pytest\nfrom pkg import mod_c\n\n\n"
                "@pytest.mark.browser\ndef test_only_browser() -> None:\n    assert mod_c.VALUE == 99\n"
            ),
        },
        "baseline",
    )
    repo.commit({"pkg/mod_c.py": "VALUE = 2\n"}, "change")
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg") == 0
    assert "only browser tests are affected" in capsys.readouterr().out


# spec: PIPE-RELEASE-R007.18
def test_the_marker_is_not_browser_alone_without_a_declared_expression(repo: Repo) -> None:
    from pipelines_hooks.ci_replica.fast_tests import marker_expression

    assert marker_expression(repo.root) == "not browser"


# spec: PIPE-RELEASE-R007.18
def test_fast_tests_honors_a_marker_declared_in_pytest_ini(repo: Repo) -> None:
    base = repo.commit(
        {
            "pytest.ini": '[pytest]\naddopts = -m "not integration"\n',
            "pkg/mod_i.py": "VALUE = 1\n",
            "tests/test_i.py": (
                "import pytest\nfrom pkg import mod_i\n\n\n"
                "@pytest.mark.integration\ndef test_ci_only() -> None:\n    raise AssertionError('declared CI-only')\n\n\n"
                "def test_plain() -> None:\n    assert mod_i.VALUE >= 1\n"
            ),
        },
        "declare",
    )
    repo.commit({"pkg/mod_i.py": "VALUE = 2\n"}, "change")
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg") == 0


# spec: PIPE-RELEASE-R007.18
def test_fast_tests_honors_a_marker_declared_in_pyproject(repo: Repo) -> None:
    base = repo.commit(
        {
            "pyproject.toml": (
                '[project]\nname = "fixture"\nversion = "0"\n\n'
                '[tool.pipelines_hooks]\npackages = ["pkg"]\n\n'
                '[tool.pytest.ini_options]\naddopts = ["-m", "not integration"]\n'
            ),
            "pkg/mod_p.py": "VALUE = 1\n",
            "tests/test_p.py": (
                "import pytest\nfrom pkg import mod_p\n\n\n"
                "@pytest.mark.integration\ndef test_ci_only() -> None:\n    raise AssertionError('declared CI-only')\n\n\n"
                "def test_plain() -> None:\n    assert mod_p.VALUE >= 1\n"
            ),
        },
        "declare",
    )
    repo.commit({"pkg/mod_p.py": "VALUE = 2\n"}, "change")
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg") == 0


# spec: PIPE-RELEASE-R007.18
def test_fast_tests_parenthesizes_a_declared_or_expression(repo: Repo) -> None:
    base = repo.commit(
        {
            "pytest.ini": '[pytest]\naddopts = -m "not integration or not cargo_gate"\n',
            "pkg/mod_o.py": "VALUE = 1\n",
            "tests/test_o.py": (
                "import pytest\nfrom pkg import mod_o\n\n\n"
                "@pytest.mark.browser\ndef test_browser_only() -> None:\n    raise AssertionError('browser tests never run here')\n\n\n"
                "def test_plain() -> None:\n    assert mod_o.VALUE >= 1\n"
            ),
        },
        "declare",
    )
    repo.commit({"pkg/mod_o.py": "VALUE = 2\n"}, "change")
    assert repo.run("fast-tests", "--base-ref", base, "--src-root", "pkg") == 0


# spec: PIPE-RELEASE-R007.18
def test_the_declared_marker_follows_pytest_file_precedence(tmp_path: Path) -> None:
    from pipelines_hooks.ci_replica.fast_tests import declared_marker

    (tmp_path / "pytest.ini").write_text('[pytest]\naddopts = -m "ini_m"\n')
    (tmp_path / "pyproject.toml").write_text('[tool.pytest.ini_options]\naddopts = ["-m", "pyproject_m"]\n')
    (tmp_path / "tox.ini").write_text("[pytest]\naddopts = -m 'tox_m'\n")
    (tmp_path / "setup.cfg").write_text("[tool:pytest]\naddopts = -m 'cfg_m'\n")
    assert declared_marker(tmp_path) == "ini_m"
    (tmp_path / "pytest.ini").unlink()
    assert declared_marker(tmp_path) == "pyproject_m"
    (tmp_path / "pyproject.toml").unlink()
    assert declared_marker(tmp_path) == "tox_m"
    (tmp_path / "tox.ini").unlink()
    assert declared_marker(tmp_path) == "cfg_m"


# spec: PIPE-RELEASE-R007.18
def test_the_composed_marker_parenthesizes_the_declared_expression(tmp_path: Path) -> None:
    from pipelines_hooks.ci_replica.fast_tests import marker_expression

    (tmp_path / "pytest.ini").write_text('[pytest]\naddopts = -m "not integration or not slow"\n')
    assert marker_expression(tmp_path) == "(not integration or not slow) and not browser"
