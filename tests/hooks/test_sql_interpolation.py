"""PIPE-GATES-R114.1: SQL statement text is never built by interpolation."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipelines_hooks.code import sql_interpolation
from tests.hooks import conftest
from tests.hooks.conftest import HOOK_REPOSITORY, Repo

# Re-registered here: another test module imports the conftest first, so pytest may not register its fixture.
repo = conftest.repo

pytestmark = pytest.mark.spec("PIPE-GATES-R114.1")

# The fixture sources are plain literals: this gate scans this repository's own tracked
# Python (test_the_gate_is_clean_on_its_own_repository), so the violation shapes live
# inside the fixture strings, never in the test module's own source.

_FSTRING_SITE = 'def fetch(cursor, name):\n    return cursor.execute(f"SELECT * FROM users WHERE name = {name}")\n'

_PERCENT_SITE = (
    "def fetch(cursor, ident):\n"
    '    query = "SELECT * FROM users WHERE name = %s" % (ident,)\n'
    "    return cursor.execute(query, ())\n"
)

_CONCAT_SITE = 'def fetch(cursor, table):\n    query = "SELECT * FROM " + table\n    return cursor.execute(query)\n'

_FORMAT_SITE = (
    "def fetch(cursor, table, cols):\n"
    '    query = "SELECT {} FROM {}".format(table, cols)\n'
    "    return cursor.execute(query)\n"
)

_UNGUARDED_IDENTIFIER = 'def fetch(cursor, table):\n    return cursor.execute(f"SELECT * FROM {table}")\n'

_GUARDED_IDENTIFIER = (
    "from security import validate_identifier\n"
    "\n"
    "def fetch(cursor, table):\n"
    "    name = validate_identifier(table)\n"
    '    return cursor.execute(f"SELECT * FROM {name}")\n'
)

_CONSTANT_IDENTIFIER = 'USERS = "users"\n\ndef fetch(cursor):\n    return cursor.execute(f"SELECT * FROM {USERS}")\n'

_LOCAL_HELPER_IDENTIFIER = (
    "def safe_table(name):\n"
    "    return validate_sql_identifier(name)\n"
    "\n"
    "def fetch(cursor, table):\n"
    "    name = safe_table(table)\n"
    '    return cursor.execute(f"SELECT * FROM {name}")\n'
)

_VALUE_SLOT_WITH_GUARD = (
    "from security import validate_identifier\n"
    "\n"
    "def fetch(cursor, name):\n"
    "    safe = validate_identifier(name)\n"
    '    return cursor.execute(f"SELECT * FROM users WHERE name = {safe}")\n'
)

_PROSE = 'def announce(count):\n    return f"the query selected {count} rows"\n'

_PARAMETERIZED = (
    'def fetch(cursor, ident):\n    return cursor.execute("SELECT * FROM users WHERE name = %s", (ident,))\n'
)

_BROKEN = "def broken(:\n    pass\n"

_POLICY = (
    "[project]\n"
    'name = "fixture"\n'
    'version = "0"\n'
    "\n"
    "[tool.pipelines_hooks.sql_interpolation]\n"
    'exclude = ["pkg/skip.py"]\n'
)


def test_an_interpolated_query_at_a_sink_is_refused_with_a_located_finding(repo: Repo, capsys) -> None:
    repo.commit({"pkg/query.py": _FSTRING_SITE})
    assert repo.run("sql-interpolation") == 1
    out = capsys.readouterr().out
    assert "SQL_INTERPOLATION pkg/query.py:2" in out
    assert "FAIL" in out


def test_percent_concat_and_format_forms_are_refused(repo: Repo, capsys) -> None:
    repo.commit({"pkg/percent.py": _PERCENT_SITE, "pkg/concat.py": _CONCAT_SITE, "pkg/format.py": _FORMAT_SITE})
    assert repo.run("sql-interpolation") == 1
    out = capsys.readouterr().out
    assert "SQL_INTERPOLATION pkg/percent.py:2" in out
    assert "SQL_INTERPOLATION pkg/concat.py:2" in out
    assert "SQL_INTERPOLATION pkg/format.py:2" in out


def test_an_identifier_slot_is_refused_unless_guarded(repo: Repo, capsys) -> None:
    repo.commit({"pkg/bad.py": _UNGUARDED_IDENTIFIER})
    assert repo.run("sql-interpolation") == 1
    assert "SQL_INTERPOLATION pkg/bad.py:2" in capsys.readouterr().out
    capsys.readouterr()
    repo.commit(
        {
            "pkg/bad.py": _GUARDED_IDENTIFIER,
            "pkg/constant.py": _CONSTANT_IDENTIFIER,
            "pkg/helper.py": _LOCAL_HELPER_IDENTIFIER,
        }
    )
    assert repo.run("sql-interpolation") == 0
    assert "0 violations in" in capsys.readouterr().out


def test_a_value_slot_is_refused_even_when_guarded(repo: Repo, capsys) -> None:
    repo.commit({"pkg/value.py": _VALUE_SLOT_WITH_GUARD})
    assert repo.run("sql-interpolation") == 1
    out = capsys.readouterr().out
    assert "SQL_INTERPOLATION pkg/value.py:5" in out
    assert "FAIL" in out


def test_prose_and_parameterized_queries_are_clean(repo: Repo, capsys) -> None:
    repo.commit({"pkg/prose.py": _PROSE, "pkg/parameterized.py": _PARAMETERIZED})
    assert repo.run("sql-interpolation") == 0
    out = capsys.readouterr().out
    # The fixture baseline commits pkg/__init__.py, so the universe is three files.
    assert "OK (0 violations in 3 file(s))" in out


def test_an_empty_universe_and_a_syntax_error_refuse(tmp_path: Path, capsys) -> None:
    # The shared fixture commits a .py baseline, so the empty universe needs a bare repo.
    bare = Repo(tmp_path / "bare")
    bare.root.mkdir()
    bare.git("init", "-q", "-b", "main")
    bare.commit({"README.md": "# fixture\n"})
    assert bare.run("sql-interpolation") == 2
    assert "CANNOT RUN" in capsys.readouterr().err
    capsys.readouterr()
    bare.commit({"pkg/broken.py": _BROKEN})
    assert bare.run("sql-interpolation") == 2
    assert "CANNOT RUN" in capsys.readouterr().err


def test_the_exclude_policy_drops_a_named_file(repo: Repo, capsys) -> None:
    repo.commit({"pyproject.toml": _POLICY, "pkg/skip.py": _FSTRING_SITE, "pkg/keep.py": _FSTRING_SITE})
    assert repo.run("sql-interpolation") == 1
    out = capsys.readouterr().out
    assert "SQL_INTERPOLATION pkg/keep.py:2" in out
    assert "pkg/skip.py" not in out


def test_the_gate_is_clean_on_its_own_repository() -> None:
    assert sql_interpolation.main(["--root", str(HOOK_REPOSITORY)]) == 0
