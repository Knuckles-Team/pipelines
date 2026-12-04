"""Load ``.config/check-inputs.toml``: one ``[checks."<id>"]`` table per check (PIPE-GATES-R110.1)."""

from __future__ import annotations

import fnmatch
import sys
import tomllib
from collections.abc import Mapping
from pathlib import Path

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.results.model import DEFAULT_MAX_AGE_DAYS, MAX_AGE_BOUNDS, CheckDeclaration

DECLARATION_PATH = ".config/check-inputs.toml"
LIST_KEYS = ("files", "config", "tools", "commands", "env")
KNOWN_KEYS = frozenset({*LIST_KEYS, "volatile", "max_age_days"})


class DeclarationError(CannotRun):
    """The declaration file names a key or value this package does not define."""


def _strings(check: str, key: str, value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise DeclarationError(f"DECLARATION_UNKNOWN_KEY: {check}.{key} must be a list of non-empty strings")
    return tuple(value)


def _declaration(check: str, table: object) -> CheckDeclaration:
    if not isinstance(table, dict):
        raise DeclarationError(f"DECLARATION_UNKNOWN_KEY: checks.{check} must be a table")
    unknown = sorted(set(table) - KNOWN_KEYS)
    if unknown:
        raise DeclarationError(f"DECLARATION_UNKNOWN_KEY: {check}: {', '.join(unknown)}")
    lists = {key: _strings(check, key, table[key]) for key in LIST_KEYS if key in table}
    volatile = table.get("volatile", False)
    age = table.get("max_age_days", DEFAULT_MAX_AGE_DAYS)
    low, high = MAX_AGE_BOUNDS
    if not isinstance(volatile, bool) or isinstance(age, bool) or not isinstance(age, int) or not low <= age <= high:
        raise DeclarationError(
            f"DECLARATION_UNKNOWN_KEY: {check}: volatile is a boolean and max_age_days an integer from {low} to {high}"
        )
    return CheckDeclaration(id=check, volatile=volatile, max_age_days=age, **lists)


def parse_declarations(text: str) -> Mapping[str, CheckDeclaration]:
    """The declarations a document holds, keyed by check id."""
    try:
        document = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise DeclarationError(f"{DECLARATION_PATH} is not valid TOML: {exc}") from exc
    unknown = sorted(set(document) - {"checks"})
    if unknown:
        raise DeclarationError(f"DECLARATION_UNKNOWN_KEY: {', '.join(unknown)}")
    checks = document.get("checks", {})
    if not isinstance(checks, dict):
        raise DeclarationError("DECLARATION_UNKNOWN_KEY: checks must be a table of tables")
    return {check: _declaration(check, table) for check, table in checks.items()}


def load_declarations(root: Path) -> Mapping[str, CheckDeclaration]:
    """Every declaration of the repository at ``root``; none when it has no declaration file."""
    path = root / DECLARATION_PATH
    if not path.is_file():
        return {}
    return parse_declarations(path.read_text(encoding="utf-8"))


def match(declarations: Mapping[str, CheckDeclaration], check_id: str) -> CheckDeclaration | None:
    """The declaration of ``check_id``: an exact id, else the first template (an id with ``*``) it fits."""
    exact = declarations.get(check_id)
    if exact is not None:
        return exact
    for pattern, declaration in declarations.items():
        if "*" in pattern and fnmatch.fnmatchcase(check_id, pattern):
            return declaration
    return None


def fill(declaration: CheckDeclaration, check_id: str, params: Mapping[str, str]) -> CheckDeclaration:
    """The declaration of ``check_id`` with ``{name}`` replaced by each ``--param`` value in its globs and commands.

    ``{python}`` is always this interpreter, so a declared tool can ask the environment the gate runs in.
    """

    values = {"python": sys.executable, **params}

    def apply(items: tuple[str, ...]) -> tuple[str, ...]:
        filled = []
        for item in items:
            for name, value in values.items():
                item = item.replace("{" + name + "}", value)
            filled.append(item)
        return tuple(filled)

    return CheckDeclaration(
        id=check_id,
        files=apply(declaration.files),
        config=apply(declaration.config),
        tools=apply(declaration.tools),
        commands=apply(declaration.commands),
        env=declaration.env,
        volatile=declaration.volatile,
        max_age_days=declaration.max_age_days,
    )
