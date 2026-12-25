"""PIPE-GATES-R104.3: the assignment rules pass a name that is assigned its own text, and nothing close to it."""

from __future__ import annotations

import pytest

from pipelines_hooks.security.sanitizer import line_secret_labels

pytestmark = pytest.mark.spec("PIPE-GATES-R104.3")

NAMES = ("SECRET_REFERENCE_REFUSED", "NAMED_SECRET_OUT_OF_SCOPE", "REFUSED_BECAUSE_OF_TOKEN")
OTHER_VALUES = {
    "longer": ("SECRET_REFERENCE_REFUSED", "SECRET_REFERENCE_REFUSED_9fk2"),
    "shorter": ("NAMED_SECRET_OUT_OF_SCOPE", "SECRET_OUT_OF_SCOPE"),
    "other letters": ("SECRET_REFERENCE_REFUSED", "SECRET_REFERENCE_REFUSEX"),
    "lower case value": ("SECRET_REFERENCE_REFUSED", "secret_reference_refused"),
    "lower case name": ("secret_reference_refused", "secret_reference_refused"),
}


# The line is joined here, so that no line of this file is itself an assignment that the gate reads.
def assigned(name: str, value: str) -> str:
    return name + " = " + f'"{value}"'


@pytest.mark.parametrize("name", NAMES)
def test_a_name_assigned_its_own_text_is_no_finding(name: str) -> None:
    assert line_secret_labels(assigned(name, name)) == []


@pytest.mark.parametrize(("name", "value"), OTHER_VALUES.values(), ids=OTHER_VALUES)
def test_a_value_that_is_not_the_whole_name_is_found(name: str, value: str) -> None:
    assert line_secret_labels(assigned(name, value)) == ["Generic Secret Assignment"]


def test_a_second_value_and_a_known_form_on_the_line_are_still_found() -> None:
    own = assigned("SECRET_REFERENCE_REFUSED", "SECRET_REFERENCE_REFUSED")
    other = assigned("OTHER_SECRET", "q7Zk3Zk3Zk3Zk3Zk3Zk3")
    assert line_secret_labels(f"{own}; {other}") == ["Generic Secret Assignment"]
    key = "AKIA" + "QWJKXZPL7VNBTRW2"
    assert set(line_secret_labels(assigned(key, key))) == {"AWS access key"}
