"""PIPE-GATES-R016.117: the quick look before the full scan never hides a finding.

Every form is planted next to every line break that ``splitlines`` knows, and the answer is
compared with the full reading: character by character, or line by line.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from pipelines_hooks.privacy import classify, hosts, patterns
from pipelines_hooks.privacy.identity_scan import _groups, group_matches, scan_prohibited_identities
from pipelines_hooks.security.sanitizer import content_violations, line_secret_labels

pytestmark = pytest.mark.spec("PIPE-GATES-R016.117")

BREAKS = ("\n", "\r\n", "\r", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e", "\x85", "\u2028", "\u2029")
CATALOG = (b"velora", b"quasarplum", "vel\u00f6ra".encode(), b"with-dash", b"")
NAMES = (
    "velora VELORA MODEL-velora-v2 MODEL_velora_v2 vel_ora v-e-l_o--r__a _velora_ -velora- xvelora veloran Veloran "
    "VeloraModel myVeloraTool vel.ora velora1 1velora velora\u0301 \u00e9velora velora\u00e9 \u03c0velora vel\u200bora "
    "QuasarPlum quasar_plum my-quasar-plum vel\u00f6ra with-dash withdash \uff56elora"
).split()
_VALUE = "q7" + "Zk3" * 8
SECRETS = (
    "ghp_" + "a1B2" * 10,
    "github" + "_pat_" + "a1B2" * 21,
    "glpat-" + "a1B2" * 6,
    "-----BEGIN RSA PRIVATE" + " KEY-----",
    "AKIA" + "ABCDEFGHIJKLMNOP",
    "xoxb-" + "1a2b" * 6,
    "sk-lf-" + "a1b2" * 6,
    "client_secret = " + f"'{_VALUE}'",
    "TOKEN: " + f'"{_VALUE}"',
)
_USER = "wren" + "low"
_ROOTS = ("/home", "/Users", "/mnt/c/Users", "C:\\Users", "c:/USERS", "C:/U\u017fers")
HOMES = tuple(("\\" if "\\" in root else "/").join((root, _USER, "x")) for root in _ROOTS)
ENDPOINTS = tuple("db.prod" + ending for ending in (".corp", ".arpa", ".lan", ".internal", ".svc.cluster.local"))


def _full_reading(path: Path) -> list[tuple[int, str]]:
    with path.open("rb") as stream:
        return [(line, group.decode()) for line, group in _groups(stream) if group_matches(group, CATALOG)]


@pytest.mark.parametrize("line_break", BREAKS)
@pytest.mark.parametrize("name", NAMES)
def test_the_quick_look_finds_what_the_full_reading_finds(tmp_path: Path, name: str, line_break: str) -> None:
    path = tmp_path / "text.md"
    path.write_bytes(f"start{line_break}{name}{line_break}({name}) end".encode())
    found = scan_prohibited_identities(tmp_path, [path], CATALOG)
    assert [(hit.line, hit.evidence) for hit in found] == _full_reading(path)


def test_the_names_hold_both_answers(tmp_path: Path) -> None:
    path = tmp_path / "text.md"
    path.write_text("\n".join(NAMES), encoding="utf-8")
    assert 10 < len(_full_reading(path)) < len(NAMES)


def test_a_name_beside_broken_utf8_or_in_no_file_text(tmp_path: Path) -> None:
    broken, empty = tmp_path / "broken.md", tmp_path / "empty.md"
    broken.write_bytes(b"\xc3velora \xff\xfe\n")
    empty.write_bytes(b"")
    found = scan_prohibited_identities(tmp_path, [broken, empty], CATALOG)
    assert [(hit.path, hit.evidence) for hit in found] == [("broken.md", "velora")]


@pytest.mark.parametrize("line_break", BREAKS)
@pytest.mark.parametrize("secret", SECRETS)
def test_a_secret_is_found_beside_every_line_break(secret: str, line_break: str) -> None:
    text = f"a{line_break}{secret}{line_break}b"
    assert any(line_secret_labels(line) for line in text.splitlines())
    assert content_violations(text.encode(), Path("x.md"))


@pytest.mark.parametrize("home", HOMES)
def test_every_form_of_a_home_path_is_found(home: str) -> None:
    assert patterns.HOME_PATH_RE.search(home)
    assert patterns.has_real_home_path(f"path {home}")


@pytest.mark.parametrize("endpoint", ENDPOINTS)
def test_every_ending_of_an_internal_name_is_found(endpoint: str) -> None:
    assert hosts.internal_endpoint_in_line(f"url {endpoint}")


@pytest.mark.parametrize("scheme", ["postgres", "HTTPS", "git+ssh"])
def test_a_credential_in_an_address_is_found(scheme: str) -> None:
    assert patterns.credential_uri_leak(f"{scheme}://svc:{_VALUE}@db.prod.net/x")


@pytest.mark.parametrize("name", ["wrenlow", "Wrenlow", "wr\u00e9n"])
def test_an_attributed_name_is_found_in_any_case(name: str) -> None:
    line = f"author: {name.upper()}"
    assert classify.classify_line(
        line, identifiers=frozenset(), deployment_doc=False, display_names=frozenset({"nobody", name})
    ) == {"local account or host identifier"}


def test_a_name_in_letters_that_count_as_ascii_is_found() -> None:
    """``re`` takes a few letters beyond ASCII for an ASCII one, such as the dotless i."""
    names = frozenset(chr(code) for code in range(ord("a"), ord("z") + 1))
    taken = [
        (name, letter)
        for letter in map(chr, range(0x80, 0x20000))
        for name in ("i", "k", "s")
        if re.fullmatch(name, letter.casefold(), re.IGNORECASE)
    ]
    assert {letter for _, letter in taken} >= {"\u0131", "\u017f", "\u212a"}
    others = "".join(sorted(names - {"i", "k", "s"}))
    assert not any(re.fullmatch(f"[{others}]", chr(code).casefold(), re.I) for code in range(0x80, 0x20000))
    for name, letter in taken:
        line = f"author: wren{letter}low"
        assert classify.classify_line(
            line, identifiers=frozenset(), deployment_doc=False, display_names=frozenset({f"wren{name}low"})
        ) == {"local account or host identifier"}, ascii(letter)


def test_every_identifier_is_looked_for() -> None:
    for host in ("alpha-box", "beta.box"):
        found = classify.classify_line(
            f"on {host.upper()}!", identifiers=frozenset({"alpha-box", "beta.box"}), deployment_doc=False
        )
        assert found == {"local account or host identifier"}
    assert not classify.classify_line("on betaxbox", identifiers=frozenset({"beta.box"}), deployment_doc=False)
