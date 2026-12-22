"""PIPE-GATES-R016.117: a pattern added later cannot be passed over by the quick look.

The tests read the structure of each pattern. From it they write the shortest texts of every form the
pattern has, with a filler where any character may stand, and ask the quick look about each of them.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from re import _compiler, _constants as op, _parser  # type: ignore[attr-defined]

import pytest

from pipelines_hooks.privacy import hosts, patterns
from pipelines_hooks.security.sanitizer import SECRET_PATTERNS

pytestmark = pytest.mark.spec("PIPE-GATES-R016.117")

FILLER = "\0"
BREAKS = "\n\r\x0b\x0c\x1c\x1d\x1e\x85\u2028\u2029"
#: How a letter is written where the case does not count; i, k and s have further forms.
CASES: tuple[Callable[[str], str], ...] = (
    str.lower,
    str.upper,
    lambda text: text.lower().replace("s", "\u017f").replace("k", "\u212a").replace("i", "\u0131"),
    lambda text: text.lower().replace("i", "\u0130"),
)
REPEATS = (op.MAX_REPEAT, op.MIN_REPEAT)


def _joined(left: set[str], right: set[str]) -> set[str]:
    found = {re.sub(f"{FILLER}+", FILLER, a + b) for a in left for b in right}
    assert len(found) < 20_000, "the pattern has too many forms to check"
    return found


def _forms(tree, ignore_case: bool, case: Callable[[str], str]) -> set[str]:
    texts = {""}
    for node, value in tree:
        texts = _joined(texts, _node_forms(node, value, ignore_case, case))
    return texts


def _node_forms(node, value, ignore_case: bool, case: Callable[[str], str]) -> set[str]:
    if node is op.LITERAL:
        return {case(chr(value)) if ignore_case else chr(value)}
    if node in (op.AT, op.ASSERT, op.ASSERT_NOT):
        return {""}
    if node is op.BRANCH:
        return set().union(*(_forms(tree, ignore_case, case) for tree in value[1]))
    if node is op.SUBPATTERN:
        _group, added, removed, tree = value
        inside = (ignore_case or bool(added & re.IGNORECASE)) and not removed & re.IGNORECASE
        return _forms(tree, inside, case)
    if node in REPEATS:
        least, most, tree = value
        once = _forms(tree, ignore_case, case)
        found = {""} if least == 0 else set()
        found |= once if least <= 1 else set()
        return found | (_joined(_joined(once, {FILLER}), once) if most > 1 else set())
    if node is op.IN and len(value) <= 4 and all(kind is op.LITERAL for kind, _ in value):
        return {case(chr(char)) if ignore_case else chr(char) for _, char in value}
    return {FILLER}


def _passed_over(pattern: re.Pattern[str], quick_look: Callable[[str], bool]) -> set[str]:
    """Every form of ``pattern`` that the quick look calls impossible."""
    tree = _parser.parse(pattern.pattern, pattern.flags)
    ignore_case = bool(pattern.flags & re.IGNORECASE)
    return {text for case in CASES for text in _forms(tree, ignore_case, case) if not quick_look(text)}


def _matches_a_break(state, node) -> bool:
    single = _compiler.compile(_parser.SubPattern(state, [node]))
    return any(single.search(char) for char in BREAKS)


def _tied_to_the_line(tree, refused: bool = False) -> Iterator[str]:
    """What can match on one line and not in the whole text. ``refused`` is the inside of a negative look."""
    for node, value in tree:
        if node is op.AT:
            if value is not op.AT_BOUNDARY:
                yield str(value)
        elif node in (op.ASSERT, op.ASSERT_NOT):
            yield from _tied_to_the_line(value[1], refused or node is op.ASSERT_NOT)
        elif node is op.BRANCH:
            for branch in value[1]:
                yield from _tied_to_the_line(branch, refused)
        elif node is op.SUBPATTERN or node in REPEATS:
            yield from _tied_to_the_line(value[-1], refused)
        elif node in (op.LITERAL, op.NOT_LITERAL, op.IN, op.ANY, op.GROUPREF):
            if refused and (node is op.GROUPREF or _matches_a_break(tree.state, (node, value))):
                yield f"a negative look at {node}"
        else:
            yield str(node)


def _line_ties(pattern: re.Pattern[str]) -> list[str]:
    return list(_tied_to_the_line(_parser.parse(pattern.pattern, pattern.flags)))


@pytest.mark.parametrize(
    ("pattern", "quick_look"),
    [
        (patterns.HOME_PATH_RE, patterns.may_hold_home_path),
        (patterns.CREDENTIAL_URI_RE, patterns.may_hold_credential_uri),
        (hosts.BARE_INTERNAL_HOSTNAME_RE, hosts.may_hold_internal_name),
    ],
    ids=["home path", "credential address", "internal name"],
)
def test_no_form_of_a_pattern_is_passed_over(pattern: re.Pattern[str], quick_look: Callable[[str], bool]) -> None:
    assert _passed_over(pattern, quick_look) == set()


@pytest.mark.parametrize(
    ("pattern", "added", "quick_look"),
    [
        (patterns.HOME_PATH_RE, r"/srv/people/\w+", patterns.may_hold_home_path),
        (patterns.HOME_PATH_RE, r"/Home/\w+", patterns.may_hold_home_path),
        (patterns.CREDENTIAL_URI_RE, r"\w+:\w+@db", patterns.may_hold_credential_uri),
        (patterns.HOME_PATH_RE, r"/private/\w+", lambda text: "/private/" in text.casefold()),
        (hosts.BARE_INTERNAL_HOSTNAME_RE, r"\w+\.(?:lan|home)", hosts.may_hold_internal_name),
        (hosts.BARE_INTERNAL_HOSTNAME_RE, r"\w+\.?lan", hosts.may_hold_internal_name),
    ],
)
def test_a_form_added_without_its_quick_word_is_reported(
    pattern: re.Pattern[str], added: str, quick_look: Callable[[str], bool]
) -> None:
    longer = re.compile(f"(?:{pattern.pattern.removeprefix('(?i)')})|{added}", pattern.flags)
    assert _passed_over(longer, quick_look)


@pytest.mark.parametrize(("label", "pattern"), SECRET_PATTERNS, ids=[label for label, _ in SECRET_PATTERNS])
def test_a_secret_pattern_matches_the_same_on_a_line_and_in_the_text(label: str, pattern: re.Pattern[str]) -> None:
    assert _line_ties(pattern) == []


@pytest.mark.parametrize(
    "tied",
    [
        "^key-x",
        "key-x$",
        r"\Akey-x",
        r"key-x\Z",
        r"(?<!\s)key-x",
        r"key-x(?!\W)",
        "key-[^x]++",
        "(?>key-.*)x",
        "(?=^)k",
        "key-x(?=$)",
        r"key-x(?!\s)",
        "key-x(?!.\\w)",
    ],
)
def test_a_pattern_tied_to_the_line_is_reported(tied: str) -> None:
    assert _line_ties(re.compile(tied))


@pytest.mark.parametrize("char", BREAKS)
def test_a_negative_look_at_any_line_break_is_reported(char: str) -> None:
    assert _line_ties(re.compile(f"key-x(?![{char}x])"))
    assert _line_ties(re.compile(f"(?<!{char})key-x"))
    assert len(f"a{char}b".splitlines()) == 2


def test_the_free_forms_are_not_reported() -> None:
    assert _line_ties(re.compile(r"\b(?<![\w-])(?P<a>key-\w{3,}|x?)(?![\w-])(?=\s)")) == []
