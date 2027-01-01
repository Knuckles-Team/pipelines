"""The video hosting rule and its digest gate (PIPE-PAGES-R071.1 to R071.5).

The hosting reference states the rule; the digest script is the reference
implementation of the re-render rule. These tests bind both: the doc
contracts read the reference, and the CLI tests drive the script through its
real entry point on fixture trees.
"""

# spec: PIPE-PAGES-R071

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "reference" / "video-hosting.md"
SCRIPT = ROOT / "scripts" / "video_digest.py"


def _load_script():
    spec = importlib.util.spec_from_file_location("video_digest", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_tree(tmp_path: Path, *, digest: str | None = None) -> Path:
    video_dir = tmp_path / "docs" / "video"
    video_dir.mkdir(parents=True)
    (video_dir / "script.json").write_text(
        json.dumps(
            {
                "topic": "fixture",
                "voice": "af_heart",
                "speed": 165,
                "sentences": [{"text": "One sentence.", "source": "README.md", "beat": "hook"}],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (video_dir / "scene.json").write_text(
        json.dumps({"title": "Fixture", "palette": {"bg1": "#101418"}}, indent=2),
        encoding="utf-8",
    )
    if digest is not None:
        (video_dir / "digest.json").write_text(
            json.dumps({"digest": digest, "release_tag": "film-0.1.0"}),
            encoding="utf-8",
        )
    return video_dir


def _run_cli(video_dir: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--video-dir", str(video_dir), *extra],
        capture_output=True,
        text=True,
        check=False,
    )


# spec: PIPE-PAGES-R071.1
def test_the_reference_doc_states_the_asset_set_and_the_digest_check() -> None:
    text = REFERENCE.read_text(encoding="utf-8")
    assert "film-<version>" in text and "video-<version>" not in text
    for asset in (
        "player.json",
        "captions.vtt",
        "poster.jpg",
        "poster-play.jpg",
        "final.mp4",
        "final-720.mp4",
        "audit.jpg",
        "digest.json",
    ):
        assert f"| `{asset}` |" in text, asset
    assert "immutable" in text
    assert "no git history" in text
    assert "`served`: `final-720.mp4`" in text  # a connector film puts one size on the site
    assert "--check" in text
    for code in ("SCENE_DIGEST_STALE", "FILM_TAG_UNSOUND", "FILM_TAG_STARTS_WORKFLOW"):
        assert code in text, code


# spec: PIPE-PAGES-R071.1
@pytest.mark.parametrize("tag", ["video-1.0.0", "v1.0.0", "film-1", "1.0.0", None])
def test_a_tag_that_is_no_film_tag_is_refused(tmp_path: Path, tag: str | None) -> None:
    module = _load_script()
    with pytest.raises(module.VideoDigestError, match="FILM_TAG_UNSOUND"):
        module.check_tag(tag, tmp_path)


# spec: PIPE-PAGES-R071.1
@pytest.mark.parametrize(
    ("triggers", "starts"),
    [
        ("{push: {tags: ['v*', '!v*-rc.*']}}", False),
        ("{push: {branches: [main]}, pull_request: null}", False),
        ("{push: {tags: ['**', '!film-*']}}", False),
        ("{push: {tags-ignore: ['film-*']}}", False),
        ("{push: {tags: ['f*']}}", True),
        ("{push: {tags: ['**']}}", True),
        ("{push: {tags: ['film-[0-9]+.[0-9]+.[0-9]+']}}", True),
        ("{push: {tags-ignore: ['v*']}}", True),
        ("[push, pull_request]", True),
        ("{release: {types: [published]}}", True),
    ],
)
def test_a_film_tag_that_starts_a_workflow_is_refused(tmp_path: Path, triggers: str, starts: bool) -> None:
    module = _load_script()
    tree = _make_tree(tmp_path)
    record = {"digest": module.compute_digest(tree), "release_tag": "film-0.1.0"}
    (tree / "digest.json").write_text(json.dumps(record), encoding="utf-8")
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "release.yml").write_text(f"on: {triggers}\njobs: {{}}\n", encoding="utf-8")
    result = _run_cli(tree, "--check")
    assert result.returncode == int(starts), result.stderr
    assert ("FILM_TAG_STARTS_WORKFLOW: film-0.1.0 starts release.yml" in result.stderr) is starts


# spec: PIPE-PAGES-R071.2
def test_the_reference_doc_states_how_a_page_shows_a_film() -> None:
    text = REFERENCE.read_text(encoding="utf-8")
    assert "releases/download/film-<version>/" in text
    assert "copies the files beside the page" in text
    assert "application/octet-stream" in text
    assert "SHA-256" in text
    assert "800 MB" in text


# spec: PIPE-PAGES-R071.3
def test_the_digest_is_canonical_and_deterministic(tmp_path: Path) -> None:
    module = _load_script()
    tree_a = _make_tree(tmp_path / "a")
    tree_b = _make_tree(tmp_path / "b")
    # Same content, different formatting and key order: one digest.
    script_path = tree_b / "script.json"
    data = json.loads(script_path.read_text(encoding="utf-8"))
    script_path.write_text(json.dumps(data, separators=(",", ":"), sort_keys=True), encoding="utf-8")
    assert module.compute_digest(tree_a) == module.compute_digest(tree_b)
    # A content edit changes the digest.
    data["speed"] = 100
    script_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    assert module.compute_digest(tree_a) != module.compute_digest(tree_b)
    # The digest is stable across runs.
    assert module.compute_digest(tree_a) == module.compute_digest(tree_a)
    # The record matches the sources, and check returns the digest.
    digest = module.compute_digest(tree_a)
    (tree_a / "digest.json").write_text(json.dumps({"digest": digest, "release_tag": "film-0.1.0"}), encoding="utf-8")
    assert module.check(tree_a) == digest


# spec: PIPE-PAGES-R071.4
def test_the_cli_passes_a_matching_tree(tmp_path: Path) -> None:
    module = _load_script()
    tree = _make_tree(tmp_path, digest=None)
    digest = module.compute_digest(tree)
    (tree / "digest.json").write_text(json.dumps({"digest": digest, "release_tag": "film-0.1.0"}), encoding="utf-8")
    result = _run_cli(tree, "--check")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == digest


# spec: PIPE-PAGES-R071.5
def test_the_cli_refuses_a_stale_digest_and_a_missing_source(tmp_path: Path) -> None:
    module = _load_script()
    tree = _make_tree(tmp_path, digest=None)
    digest = module.compute_digest(tree)
    (tree / "digest.json").write_text(json.dumps({"digest": digest, "release_tag": "film-0.1.0"}), encoding="utf-8")
    # A scene edit makes the record stale.
    scene_path = tree / "scene.json"
    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    scene["title"] = "Fixture two"
    scene_path.write_text(json.dumps(scene, indent=2), encoding="utf-8")
    result = _run_cli(tree, "--check")
    assert result.returncode == 1
    assert "SCENE_DIGEST_STALE" in result.stderr
    # A missing scene source refuses with its own code.
    (tree / "script.json").unlink()
    result = _run_cli(tree, "--check")
    assert result.returncode == 1
    assert "VIDEO_SOURCE_MISSING" in result.stderr
    # A missing digest record refuses with its own code.
    (tree / "script.json").write_text(json.dumps({"topic": "fixture"}), encoding="utf-8")
    (tree / "digest.json").unlink()
    result = _run_cli(tree, "--check")
    assert result.returncode == 1
    assert "DIGEST_FILE_MISSING" in result.stderr


# spec: PIPE-PAGES-R071.6
# spec: PIPE-PAGES-R071.7
def test_the_reference_doc_states_the_central_source_and_the_gates() -> None:
    text = REFERENCE.read_text(encoding="utf-8")
    assert "One central source" in text
    for code in (
        "RETIRED_NAME",
        "JARGON",
        "UNGROUNDED",
        "DEAD_LINK",
        "EMPTY_FRAME",
        "CLIPPED",
        "OVERLAP",
        "HALF_FADED",
    ):
        assert code in text, code
    assert "reviewer other than the author" in text


# spec: PIPE-PAGES-R071.8
def test_the_reference_doc_states_the_marked_video_block() -> None:
    text = REFERENCE.read_text(encoding="utf-8")
    assert "<!-- video:start -->" in text and "<!-- video:end -->" in text
    assert "never links a video that is not published" in text
