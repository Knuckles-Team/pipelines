"""Repository identity normalisation: pipelines_hooks/core/repositories.py."""

from __future__ import annotations

import pytest

from pipelines_hooks.core import repositories
from pipelines_hooks.core.repositories import canonical_repository, repository_matches, repository_slug


@pytest.mark.parametrize(
    ("value", "parts"),
    [
        ("https://github.com/Owner/Repo.git", ("Owner", "Repo")),
        ("https://github.com/Owner/Repo/", ("Owner", "Repo")),
        ("git@github.com:Owner/Repo.git", ("Owner", "Repo")),
        ("ssh://git@host/a/b/c", ("a", "b", "c")),
        ("Owner/Repo", ("Owner", "Repo")),
        ("  Owner/Repo.git  ", ("Owner", "Repo")),
        ("repo", ("repo",)),
        ("a//b", ("a", "b")),
        ("", ()),
        ("   ", ()),
        ("bad slug/repo", ()),
        ("-leading/repo", ()),
        ("owner/.hidden", ()),
        ("git@nocolon", ()),
        (42, ("42",)),
    ],
)
def test_parts_split_urls_scp_refs_and_bare_slugs(value: object, parts: tuple[str, ...]) -> None:
    assert repositories._parts(value) == parts


def test_a_dot_git_suffix_is_removed_only_once_and_only_at_the_end() -> None:
    assert repositories._parts("a/b.git.git") == ("a", "b.git")
    assert repositories._parts("a/b.github") == ("a", "b.github")


def test_canonical_repository_keeps_the_last_two_parts() -> None:
    assert canonical_repository("https://github.com/Owner/Repo.git") == "Owner/Repo"
    assert canonical_repository("ssh://git@host/group/sub/Repo") == "sub/Repo"
    assert canonical_repository("Repo") == "Repo"
    assert canonical_repository("") == ""
    assert canonical_repository("not a slug") == ""


def test_repository_slug_is_the_final_part() -> None:
    assert repository_slug("git@github.com:Owner/Repo.git") == "Repo"
    assert repository_slug("Repo") == "Repo"
    assert repository_slug("") == ""
    assert repository_slug("bad slug") == ""


def test_matching_two_qualified_refs_needs_both_owner_and_slug_ignoring_case() -> None:
    assert repository_matches("Owner/Repo", "owner/repo") is True
    assert repository_matches("https://github.com/Owner/Repo.git", "git@github.com:OWNER/REPO.git") is True
    assert repository_matches("Owner/Repo", "Other/Repo") is False
    assert repository_matches("Owner/Repo", "Owner/Other") is False


def test_matching_with_a_bare_slug_compares_slugs_only() -> None:
    assert repository_matches("Owner/Repo", "REPO") is True
    assert repository_matches("repo", "Owner/Repo") is True
    assert repository_matches("repo", "other") is False
    assert repository_matches("Owner/Repo", "other") is False
    assert repository_matches("repo", "Repo") is True


def test_an_unresolvable_ref_matches_nothing_not_even_another_unresolvable_ref() -> None:
    assert repository_matches("", "") is False
    assert repository_matches("bad slug", "also bad") is False
    assert repository_matches("bad slug", "Repo") is False
    assert repository_matches("Repo", "bad slug") is False
    assert repository_matches("Repo", "") is False
