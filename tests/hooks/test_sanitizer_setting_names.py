"""PIPE-GATES-R104.2: the assignment rules pass the name of a setting and nothing that only looks like one."""

from __future__ import annotations

import pytest

from pipelines_hooks.security.sanitizer import line_secret_labels

pytestmark = pytest.mark.spec("PIPE-GATES-R104.2")

# Joined here, so that no line of this file is itself an assignment that the gate reads.
ASSIGNMENTS = ("_SECRET " + "= '{}'", "client_secret" + ': "{}"', "TOKEN" + '="{}"')
SETTING_NAMES = (
    "WEBUI_OIDC_CLIENT_SECRET",
    "OAUTH2_PROXY_CLIENT_SECRET",
    "SERVICE_ACCOUNT_TOKEN",
    "S3_BACKUP_ACCESS_KEY",
    "POSTGRES_ADMIN_PASSWORD",
)
CLOSE_TO_A_NAME = {
    "two words": "CLIENTSERVICE_SECRET",
    "one word": "QWJKXZPLMVNBTRWHGFDS",
    "one long word": "QWJKXZPLMVNBTRWHGFDS_AB_KEY",
    "digits between letters": "A7K2M9Q4_X8R5T1W6_KEY",
    "a long run of digits": "ACCESS_KEY_84915520377712",
    "digits in a word": "SERVICE_84915520377712_KEY",
    "three digits": "SERVICE_ACCOUNT123_TOKEN",
    "another last word": "WEBUI_OIDC_CLIENT_VALUE",
    "more after the name": "WEBUI_OIDC_CLIENT_SECRET_9fk2",
    "lower case": "webui_oidc_client_secret",
    "one small letter": "WEBUI_OIDC_CLIENt_SECRET",
    "a point": "WEBUI.OIDC_CLIENT_SECRET",
    "an empty word": "WEBUI__CLIENT_SECRET",
    "a leading underscore": "_WEBUI_CLIENT_SECRET",
    "a hyphen": "WEBUI_OIDC-CLIENT_SECRET",
}


@pytest.mark.parametrize("assignment", ASSIGNMENTS)
@pytest.mark.parametrize("name", SETTING_NAMES)
def test_the_name_of_a_setting_is_no_finding(name: str, assignment: str) -> None:
    assert line_secret_labels(assignment.format(name)) == []


@pytest.mark.parametrize("assignment", ASSIGNMENTS)
@pytest.mark.parametrize("value", CLOSE_TO_A_NAME.values(), ids=CLOSE_TO_A_NAME)
def test_a_value_close_to_a_setting_name_is_found(value: str, assignment: str) -> None:
    assert line_secret_labels(assignment.format(value))


def test_a_key_beside_a_setting_name_is_found() -> None:
    line = "SECRET" + " = 'WEBUI_OIDC_CLIENT_SECRET'  # " + "AKIA" + "QWJKXZPL7VNBTRW2"
    assert line_secret_labels(line) == ["AWS access key"]


def test_both_values_of_one_line_are_judged() -> None:
    line = "SECRET" + " = 'WEBUI_OIDC_CLIENT_SECRET'; OTHER_SECRET" + " = 'q7Zk3Zk3Zk3Zk3Zk3Zk3'"
    assert line_secret_labels(line) == ["Generic Secret Assignment"]
