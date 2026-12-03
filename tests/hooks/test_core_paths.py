"""Repository-relative path handling: pipelines_hooks/core/paths.py."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipelines_hooks.core import paths
from pipelines_hooks.core.paths import glob_match, normalise_path, relative_to_root, under_any


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("./a/b", "a/b"),
        ("././a", "a"),
        ("a\\b\\c", "a/b/c"),
        (".\\a", "a"),
        (".hidden/x", ".hidden/x"),
        ("../a", "../a"),
        ("a/./b", "a/./b"),
        (".", "."),
        ("./", ""),
        ("", ""),
    ],
)
def test_normalise_path_uses_forward_slashes_and_strips_only_leading_dot_slash(value: str, expected: str) -> None:
    assert normalise_path(value) == expected


def test_normalise_path_accepts_a_path_object() -> None:
    assert normalise_path(Path("./a/b")) == "a/b"


def test_normalise_path_refuses_bytes() -> None:
    with pytest.raises(ValueError, match="must be a text path, not bytes"):
        normalise_path(b"a/b")  # type: ignore[arg-type]


def test_relative_paths_resolve_under_the_root(tmp_path: Path) -> None:
    assert relative_to_root("src/a.py", tmp_path) == "src/a.py"
    assert relative_to_root("./src/../src/a.py", tmp_path) == "src/a.py"
    assert relative_to_root("src\\a.py", tmp_path) == "src/a.py"


def test_absolute_paths_resolve_when_under_the_root(tmp_path: Path) -> None:
    assert relative_to_root(str(tmp_path / "src" / "a.py"), tmp_path) == "src/a.py"
    assert relative_to_root(tmp_path / "x", tmp_path) == "x"


def test_the_root_itself_is_the_empty_relative_path(tmp_path: Path) -> None:
    assert relative_to_root(".", tmp_path) == ""
    assert relative_to_root(str(tmp_path), tmp_path) == ""


def test_traversal_and_foreign_absolute_paths_escape(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    with pytest.raises(ValueError, match="escapes"):
        relative_to_root("../outside", root)
    with pytest.raises(ValueError, match="escapes"):
        relative_to_root("/etc/passwd", root)
    with pytest.raises(ValueError, match="escapes"):
        relative_to_root(str(tmp_path / "sibling"), root)


def test_a_symlink_out_of_the_root_escapes(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    (root / "link").symlink_to(tmp_path)
    with pytest.raises(ValueError, match="escapes"):
        relative_to_root("link/x", root)


def test_empty_nul_and_drive_paths_are_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="non-empty, NUL-free"):
        relative_to_root("", tmp_path)
    with pytest.raises(ValueError, match="non-empty, NUL-free"):
        relative_to_root("a\x00b", tmp_path)
    with pytest.raises(ValueError, match="Windows drive"):
        relative_to_root("C:\\x\\y", tmp_path)
    with pytest.raises(ValueError, match="Windows drive"):
        relative_to_root("d:/x", tmp_path)


def test_contains_segments_matches_whole_segments_at_any_position() -> None:
    assert paths._contains_segments("a/target/b", "target") is True
    assert paths._contains_segments("target", "target") is True
    assert paths._contains_segments("a/b/target", "b/target") is True
    assert paths._contains_segments("a/b/target", "a/b/target") is True
    assert paths._contains_segments("a/mytarget/b", "target") is False
    assert paths._contains_segments("a/b", "a/b/c") is False
    assert paths._contains_segments("a/x/b", "a/b") is False


def test_directory_suffix_patterns_need_a_trailing_double_star() -> None:
    assert paths._matches_directory_suffix("a/b", "a/b") is False
    assert paths._matches_directory_suffix("target", "target/**") is True
    assert paths._matches_directory_suffix("target/x/y", "target/**") is True
    assert paths._matches_directory_suffix("targets/x", "target/**") is False
    assert paths._matches_directory_suffix("src/target/x", "target/**") is False
    assert paths._matches_directory_suffix("target/x", "target//**") is True
    assert paths._matches_directory_suffix("src/target/x", "**/target/**") is True
    assert paths._matches_directory_suffix("target", "**/target/**") is True
    assert paths._matches_directory_suffix("src/targets/x", "**/target/**") is False


def test_recursive_patterns_need_a_leading_double_star_slash() -> None:
    assert paths._matches_recursive("a.py", "*.py") is False
    assert paths._matches_recursive("a.py", "**/*.py") is True
    assert paths._matches_recursive("src/deep/a.py", "**/*.py") is True
    assert paths._matches_recursive("src/a.txt", "**/*.py") is False
    assert paths._matches_recursive("src/deep/a.py", "**/deep/*.py") is True
    assert paths._matches_recursive("src/other/a.py", "**/deep/*.py") is False


@pytest.mark.parametrize(
    ("path", "pattern", "expected"),
    [
        ("a.py", "*.py", True),
        ("src/a.py", "*.py", True),  # fnmatch lets * cross a slash
        ("src/a.py", "src/*.py", True),
        ("lib/a.py", "src/*.py", False),
        ("target/x", "**/target/**", True),
        ("a/target/x", "**/target/**", True),
        ("a/targets/x", "**/target/**", False),
        ("target/x", "target/**", True),
        ("a/target/x", "target/**", False),
        ("./target/x", "./target/**", True),
        ("a\\b.py", "a/*.py", True),
        ("a.py", "**/*.py", True),
        ("a/b/c.py", "**/*.py", True),
        ("a/b/c.txt", "**/*.py", False),
        ("node_modules", "**/node_modules/**", True),
        ("x", "y", False),
    ],
)
def test_glob_match(path: str, pattern: str, expected: bool) -> None:
    assert glob_match(path, pattern) is expected


def test_under_any_matches_the_prefix_itself_and_its_descendants_only() -> None:
    assert under_any("src", ("src",)) is True
    assert under_any("src/a.py", ("src",)) is True
    assert under_any("src/a/b.py", ("src/a",)) is True
    assert under_any("src2/a.py", ("src",)) is False
    assert under_any("srcs", ("src",)) is False
    assert under_any("a.py", ()) is False
    assert under_any("./src/a.py", ("./src/",)) is True
    assert under_any("src\\a.py", ("src",)) is True
    assert under_any("lib/a.py", ("src", "lib")) is True
    assert under_any("other/a.py", ("src", "lib")) is False


def test_a_missing_root_is_resolved_without_requiring_it_to_exist(tmp_path: Path) -> None:
    assert relative_to_root("a/b.py", tmp_path / "not-yet-created") == "a/b.py"
