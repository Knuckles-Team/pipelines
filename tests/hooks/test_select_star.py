"""PIPE-GATES-R114.2: production queries never select every column with a star."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipelines_hooks.code import select_star
from tests.hooks import conftest
from tests.hooks.conftest import HOOK_REPOSITORY, Repo

# Re-registered here: another test module imports the conftest first, so pytest may not register its fixture.
repo = conftest.repo

pytestmark = pytest.mark.spec("PIPE-GATES-R114.2")

# The fixture sources are plain literals: the gate excludes test paths by design
# (the rule targets production queries), and this module lives under tests/.

_SQL_BAD = "SELECT * FROM users;\nSELECT t.* FROM users t;\nSELECT\n  * FROM orders;\nSELECT DISTINCT * FROM audit;\n"

_SQL_COMMENTS = (
    "-- SELECT * FROM users;\n"
    "SELECT id FROM users; -- trailing comment\n"
    "SELECT id FROM users; /* SELECT * FROM orders */\n"
)

_PY_BAD = (
    "QUERIES = {\n"
    '    "users": "SELECT * FROM users",\n'
    "}\n"
    "\n"
    "def fetch():\n"
    '    """Docstring: SELECT * FROM secrets."""\n'
    '    return "SELECT * FROM users"\n'
)

_TS_BAD = (
    "const all = `SELECT * FROM users`;\n"
    'const quoted = "SELECT t.* FROM users";\n'
    "const built = `SELECT * FROM ${table} WHERE id = 1`;\n"
)

_TS_CLEAN = "// don't match: SELECT * FROM users\nconst pattern = /SELECT\\s+/;\nconst ok = `SELECT id FROM users`;\n"

_COUNT_STAR = "SELECT COUNT(*) AS n FROM users;\n"

_BAD_PY = 'QUERY = "SELECT * FROM t"\n'

_TEST_PATHS = {
    "tests/fixtures.py": 'QUERY = "SELECT * FROM t"\n',
    "pkg/test_things.py": 'QUERY = "SELECT * FROM t"\n',
    "pkg/conftest.py": 'QUERY = "SELECT * FROM t"\n',
    "web/app.test.ts": "SELECT * FROM t\n",
    "web/app.spec.ts": "SELECT * FROM t\n",
}

_POLICY = (
    '[project]\nname = "fixture"\nversion = "0"\n\n[tool.pipelines_hooks.select_star]\nexclude = ["pkg/skip.py"]\n'
)


def test_a_star_projection_in_sql_is_refused(repo: Repo, capsys) -> None:
    repo.commit({"queries.sql": _SQL_BAD})
    assert repo.run("select-star") == 1
    out = capsys.readouterr().out
    assert "SELECT_STAR queries.sql:1" in out
    assert "SELECT_STAR queries.sql:2" in out
    assert "SELECT_STAR queries.sql:3" in out
    assert "SELECT_STAR queries.sql:5" in out


def test_a_star_projection_in_a_python_literal_is_refused(repo: Repo, capsys) -> None:
    repo.commit({"pkg/queries.py": _PY_BAD})
    assert repo.run("select-star") == 1
    out = capsys.readouterr().out
    assert "SELECT_STAR pkg/queries.py:2" in out
    assert "SELECT_STAR pkg/queries.py:7" in out
    # The docstring is not a query: it is excluded structurally.
    assert "pkg/queries.py:6" not in out


def test_a_star_projection_in_a_typescript_literal_is_refused(repo: Repo, capsys) -> None:
    repo.commit({"web/queries.ts": _TS_BAD})
    assert repo.run("select-star") == 1
    out = capsys.readouterr().out
    assert "SELECT_STAR web/queries.ts:1" in out
    assert "SELECT_STAR web/queries.ts:2" in out
    assert "SELECT_STAR web/queries.ts:3" in out


def test_comments_counts_and_test_paths_are_clean(repo: Repo, capsys) -> None:
    repo.commit({"queries.sql": _SQL_COMMENTS + _COUNT_STAR, "web/queries.ts": _TS_CLEAN, **_TEST_PATHS})
    assert repo.run("select-star") == 0
    out = capsys.readouterr().out
    # The five test-path files leave the universe; the baseline commits pkg/__init__.py.
    assert "OK (0 violations in 3 file(s))" in out


def test_an_empty_universe_refuses(tmp_path: Path, capsys) -> None:
    # The shared fixture commits a .py baseline, so the empty universe needs a bare repo.
    bare = Repo(tmp_path / "bare")
    bare.root.mkdir()
    bare.git("init", "-q", "-b", "main")
    bare.commit({"README.md": "# fixture\n"})
    assert bare.run("select-star") == 2
    assert "CANNOT RUN" in capsys.readouterr().err


def test_the_exclude_policy_drops_a_named_file(repo: Repo, capsys) -> None:
    repo.commit({"pyproject.toml": _POLICY, "pkg/skip.py": _BAD_PY, "pkg/keep.py": _BAD_PY})
    assert repo.run("select-star") == 1
    out = capsys.readouterr().out
    assert "SELECT_STAR pkg/keep.py:1" in out
    assert "pkg/skip.py" not in out


def test_the_gate_is_clean_on_its_own_repository() -> None:
    assert select_star.main(["--root", str(HOOK_REPOSITORY)]) == 0
