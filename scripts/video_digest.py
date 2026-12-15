"""The scene content digest behind the video re-render rule (PIPE-PAGES-R071.3).

A repository's explainer video is a release asset of its dedicated immutable
``video-<version>`` release (PIPE-PAGES-R071.1). The video re-renders only
when the repository's scenes change. The change signal is the scene content
digest: the SHA-256 of the canonical JSON of the two committed scene sources,
hashed in name order. The repository records the digest in its video directory
(``digest.json``); a video release cut runs this check before any upload
(PIPE-PAGES-R071.4) and refuses a stale record.

Usage:
  python scripts/video_digest.py --video-dir docs/video    # print the digest
  python scripts/video_digest.py --video-dir docs/video --check   # verify the record

Refusals: VIDEO_SOURCE_MISSING, DIGEST_FILE_MISSING, SCENE_DIGEST_STALE.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCENE_FILES = ("script.json", "scene.json")
DIGEST_FILE = "digest.json"


class VideoDigestError(Exception):
    """A refusal the digest check names, with its code."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail


def _canonical_json_bytes(path: Path) -> bytes:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise VideoDigestError("VIDEO_SOURCE_MISSING", f"{path} is not readable JSON: {exc}") from exc
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")


def compute_digest(video_dir: Path) -> str:
    """Hash the canonical JSON of the committed scene sources, in name order."""
    missing = [name for name in SCENE_FILES if not (video_dir / name).is_file()]
    if missing:
        raise VideoDigestError(
            "VIDEO_SOURCE_MISSING",
            f"{video_dir} lacks scene source(s): {', '.join(sorted(missing))}",
        )
    digest = hashlib.sha256()
    for name in SCENE_FILES:
        digest.update(_canonical_json_bytes(video_dir / name))
    return digest.hexdigest()


def check(video_dir: Path) -> str:
    """Return the recorded digest when it matches the scene sources."""
    digest = compute_digest(video_dir)
    digest_path = video_dir / DIGEST_FILE
    if not digest_path.is_file():
        raise VideoDigestError("DIGEST_FILE_MISSING", f"{video_dir} holds no {DIGEST_FILE} record")
    try:
        record = json.loads(digest_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise VideoDigestError("DIGEST_FILE_MISSING", f"{digest_path} is not readable JSON: {exc}") from exc
    recorded = record.get("digest") if isinstance(record, dict) else None
    if recorded != digest:
        raise VideoDigestError(
            "SCENE_DIGEST_STALE",
            f"{digest_path} records {recorded!r} but the scene sources hash {digest!r}",
        )
    return digest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify the scene content digest of a repository video source.")
    parser.add_argument("--video-dir", default="docs/video", help="the video source directory")
    parser.add_argument(
        "--check",
        action="store_true",
        help="refuse unless the recorded digest matches the scene sources",
    )
    args = parser.parse_args(argv)
    video_dir = Path(args.video_dir)
    try:
        if args.check:
            digest = check(video_dir)
        else:
            digest = compute_digest(video_dir)
    except VideoDigestError as exc:
        print(f"video_digest: {exc}", file=sys.stderr)
        return 1
    print(digest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
