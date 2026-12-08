"""select-star: production queries never select every column with a star.

A ``SELECT *`` (or ``SELECT t.*``) projection couples every query to the
table's full column set: a new column changes the payload, a dropped column
breaks the reader, and the planner cannot use a covering index. The rule
targets production queries, so the gate scans the tracked ``.sql`` files
comment-aware, the Python string literals through the AST with docstrings
excluded structurally, and the TypeScript/JavaScript string and template
literals through a small scanner (row PIPE-GATES-R114.2).

A finding line is ``SELECT_STAR <path>:<line>``. ``COUNT(*)`` is an aggregate
call, comments are not queries, and test paths are fixtures by design
(constitution Article XX plants violation-shaped values), so none of them is
a finding. ``.tsx``/``.jsx`` are outside this delivery: their text content
needs a tag-aware scanner. Exit 0 clean, 1 findings, 2 cannot-run: an empty
universe or an unparsable source is a refusal, never a quiet pass. Policy
``[tool.pipelines_hooks.select_star]``: ``exclude`` is an array of glob
patterns. No baseline and no allowance.
"""

from __future__ import annotations

import argparse
import ast
import re
from pathlib import Path, PurePosixPath

from pipelines_hooks.code.sql_text import STAR_PROJECTION_RE, excluded, policy_exclude, refuse_empty_universe
from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.core.tracked import skipped, tracked_or_walked

FINDING = "SELECT_STAR"

#: The scanned source shapes: SQL files, Python literals, TypeScript/JavaScript literals.
SUFFIXES = ("*.sql", "*.py", "*.ts", "*.js")

#: Test-path components and file-name shapes: the rule targets production queries.
TEST_DIRECTORIES = frozenset({"tests", "test"})
TEST_NAME_RE = re.compile(r"^(?:test_.+\.py|.+_test\.py|conftest\.py|.+\.test\.[jt]sx?|.+\.spec\.[jt]sx?)$")

#: The characters after which a ``/`` opens a regex literal, not a division.
_REGEX_PRECEDES = frozenset("=([{,;:!&|?+-*/%<>~^")

#: The keywords after which a ``/`` opens a regex literal (``return /re/``).
_REGEX_KEYWORDS = frozenset(
    {
        "return",
        "typeof",
        "instanceof",
        "in",
        "of",
        "case",
        "do",
        "else",
        "yield",
        "await",
        "delete",
        "void",
        "throw",
        "new",
    }
)


def _is_test_path(rel: str) -> bool:
    """Whether a repository-relative path is a test fixture, not a production query."""
    parts = PurePosixPath(rel).parts
    if any(part in TEST_DIRECTORIES for part in parts[:-1]):
        return True
    return bool(TEST_NAME_RE.match(parts[-1]))


def _strip_sql_comments(text: str) -> str:
    """``--`` line comments and ``/* */`` block comments become spaces; offsets hold.

    Newlines are preserved so a finding's line number survives the strip, and
    quoted strings are stepped over so a ``--`` inside a string is data.
    """
    out = list(text)
    index = 0
    size = len(text)
    while index < size:
        char = text[index]
        if char in "'\"":
            index = _skip_sql_string(text, index)
            continue
        if text.startswith("--", index):
            end = text.find("\n", index)
            end = size if end < 0 else end
            _blank(out, index, end)
            index = end
            continue
        if text.startswith("/*", index):
            end = text.find("*/", index + 2)
            end = size if end < 0 else end + 2
            _blank(out, index, end)
            index = end
            continue
        index += 1
    return "".join(out)


def _blank(out: list[str], start: int, end: int) -> None:
    """Replace ``[start, end)`` with spaces, keeping every newline in place."""
    for index in range(start, end):
        if out[index] != "\n":
            out[index] = " "


def _skip_sql_string(text: str, start: int) -> int:
    """The index just past the SQL string opened at ``start`` (quote doubling and backslash escapes)."""
    quote = text[start]
    index = start + 1
    size = len(text)
    while index < size:
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == quote:
            if text.startswith(quote * 2, index):
                index += 2
                continue
            return index + 1
        index += 1
    return size


def _python_findings(rel: str, text: str) -> list[str]:
    """One finding per non-docstring string literal that projects a star."""
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError as exc:
        raise CannotRun(f"select-star: cannot parse {rel}: {exc}") from exc
    docstrings = _docstring_nodes(tree)
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        if id(node) in docstrings or not STAR_PROJECTION_RE.search(node.value):
            continue
        found.append(f"{FINDING} {rel}:{node.lineno}")
    return found


def _docstring_nodes(tree: ast.Module) -> set[int]:
    """The ``id()`` of every docstring: the first statement of a module, class or function body."""
    docstrings: set[int] = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        body = node.body
        if not body:
            continue
        stmt = body[0]
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
            docstrings.add(id(stmt.value))
    return docstrings


def _script_findings(rel: str, text: str) -> list[str]:
    """One finding per TypeScript/JavaScript string or template segment that projects a star."""
    found: list[str] = []
    for start, end in _string_spans(text):
        if STAR_PROJECTION_RE.search(text[start:end]):
            found.append(f"{FINDING} {rel}:{text.count(chr(10), 0, start) + 1}")
    return found


def _string_spans(text: str) -> list[tuple[int, int]]:
    """The literal-text spans of every string and template segment in a TypeScript/JavaScript source.

    Comments and regex literals are stepped over, escapes are honoured and a
    ``${...}`` expression is skipped so the literal chunks around it are read
    separately. A ``.tsx``/``.jsx`` text node would need a tag-aware scanner
    and is outside this gate.
    """
    spans: list[tuple[int, int]] = []
    index = 0
    size = len(text)
    while index < size:
        char = text[index]
        if text.startswith("//", index):
            end = text.find("\n", index)
            index = size if end < 0 else end
            continue
        if text.startswith("/*", index):
            end = text.find("*/", index + 2)
            index = size if end < 0 else end + 2
            continue
        if char == "/" and _precedes_regex(text, index):
            index = _skip_regex(text, index)
            continue
        if char in "'\"":
            content = index + 1
            end = _skip_quoted(text, content, char)
            spans.append((content, max(content, end - 1)))
            index = end
            continue
        if char == "`":
            index = _collect_template(text, index + 1, spans)
            continue
        index += 1
    return spans


def _collect_template(text: str, index: int, spans: list[tuple[int, int]]) -> int:
    """Collect the literal chunks of a template literal; return the index past its close."""
    content = index
    size = len(text)
    while index < size:
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == "`":
            spans.append((content, index))
            return index + 1
        if text.startswith("${", index):
            spans.append((content, index))
            index = _skip_expression(text, index + 2)
            content = index
            continue
        index += 1
    spans.append((content, size))
    return size


def _skip_expression(text: str, index: int) -> int:
    """Skip a ``${...}`` expression; return the index just past its closing brace."""
    size = len(text)
    depth = 1
    while index < size and depth > 0:
        char = text[index]
        if char == "{":
            depth += 1
            index += 1
            continue
        if char == "}":
            depth -= 1
            index += 1
            continue
        if char in "'\"":
            index = _skip_quoted(text, index + 1, char)
            continue
        if char == "`":
            index = _collect_template(text, index + 1, [])
            continue
        if text.startswith("//", index):
            end = text.find("\n", index)
            index = size if end < 0 else end
            continue
        if text.startswith("/*", index):
            end = text.find("*/", index + 2)
            index = size if end < 0 else end + 2
            continue
        index += 1
    return index


def _skip_quoted(text: str, index: int, quote: str) -> int:
    """Skip a JavaScript/TypeScript string; return the index just past its closing quote."""
    size = len(text)
    while index < size:
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == quote:
            return index + 1
        if char == "\n":
            return index
        index += 1
    return size


def _skip_regex(text: str, index: int) -> int:
    """Skip a regex literal; return the index just past its closing slash."""
    size = len(text)
    index += 1
    in_class = False
    while index < size:
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if in_class:
            if char == "]":
                in_class = False
        elif char == "[":
            in_class = True
        elif char == "/":
            return index + 1
        index += 1
    return size


def _precedes_regex(text: str, index: int) -> bool:
    """Whether the ``/`` at ``index`` opens a regex literal rather than a division."""
    before = text[:index].rstrip()
    if not before:
        return True
    if before[-1] in _REGEX_PRECEDES:
        return True
    word = re.search(r"[A-Za-z0-9_$]+\Z", before)
    return bool(word and word.group(0).casefold() in _REGEX_KEYWORDS)


def _file_findings(rel: str, text: str, suffix: str) -> list[str]:
    if suffix == ".sql":
        stripped = _strip_sql_comments(text)
        return [
            f"{FINDING} {rel}:{stripped.count(chr(10), 0, match.start()) + 1}"
            for match in STAR_PROJECTION_RE.finditer(stripped)
        ]
    if suffix == ".py":
        return _python_findings(rel, text)
    return _script_findings(rel, text)


def scan(root: Path) -> tuple[list[str], int]:
    """Every finding under ``root`` and the number of files scanned."""
    exclude = policy_exclude(root, "select_star")
    findings: list[str] = []
    scanned = 0
    for path in tracked_or_walked(root, SUFFIXES, root=root):
        rel = path.relative_to(root).as_posix()
        if skipped(path) or excluded(rel, exclude) or _is_test_path(rel):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise CannotRun(f"select-star: cannot read {rel}: {exc}") from exc
        scanned += 1
        findings += _file_findings(rel, text, path.suffix)
    if scanned == 0:
        raise refuse_empty_universe("select-star")
    return sorted(set(findings)), scanned


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="select-star", description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    root = repo_root(parser.parse_args(argv).root)
    found, scanned = scan(root)
    for finding in found:
        print(finding)
    if found:
        print(f"select-star: FAIL ({len(found)} violation(s) in {scanned} file(s))")
        return 1
    print(f"select-star: OK (0 violations in {scanned} file(s))")
    return 0
