"""Read the one OCI archive that holds the server images of a candidate set (PIPE-RELEASE-R029.7)."""

from __future__ import annotations

import hashlib
import json
import tarfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

BLOBS = "blobs/sha256/"


@dataclass(frozen=True)
class ImageArchive:
    """The checked archive: one index, one manifest for each platform, and the blobs they name."""

    path: Path
    index: tuple[str, str, bytes]
    manifests: tuple[tuple[str, str, bytes], ...]
    blobs: tuple[str, ...]

    def blob(self, digest: str) -> bytes:
        """The bytes of one blob, checked again at the moment of use."""
        with tarfile.open(self.path) as archive:
            return _read(archive, digest)


def _read(archive: tarfile.TarFile, digest: str) -> bytes:
    member = archive.extractfile(BLOBS + digest.removeprefix("sha256:"))
    content = member.read() if member else b""
    if "sha256:" + hashlib.sha256(content).hexdigest() != digest:
        raise ValueError(f"{digest} has other bytes")
    return content


def _load(path: Path, index: str, platforms: Mapping[str, str]) -> ImageArchive:
    with tarfile.open(path) as archive:
        members = [member for member in archive.getmembers() if not member.isdir()]
        names = [member.name for member in members]
        if len(set(names)) != len(names) or not all(member.isfile() for member in members):
            raise ValueError("a name is repeated or no plain file")
        top = archive.extractfile("index.json")
        entries: list[dict[str, Any]] = json.loads(top.read())["manifests"] if top else []
        if [entry["digest"] for entry in entries] != [index]:
            raise ValueError("it does not hold exactly the image index of the set")
        body = _read(archive, index)
        found = json.loads(body)
        named = {
            f"{item['platform']['os']}/{item['platform']['architecture']}": item["digest"]
            for item in found["manifests"]
        }
        if named != dict(platforms) or len(found["manifests"]) != len(platforms):
            raise ValueError("the image index names other platform images than the set")
        manifests, blobs = [], set()
        for item in found["manifests"]:
            content = _read(archive, item["digest"])
            manifest = json.loads(content)
            manifests.append((item["digest"], item["mediaType"], content))
            blobs |= {manifest["config"]["digest"], *(layer["digest"] for layer in manifest["layers"])}
        for digest in sorted(blobs):
            _read(archive, digest)
        wanted = {BLOBS + digest.removeprefix("sha256:") for digest in (index, *platforms.values(), *blobs)}
        if {name for name in names if name.startswith("blobs/")} != wanted:
            raise ValueError("it holds a blob that no image names")
    return ImageArchive(path, (index, found["mediaType"], body), tuple(manifests), tuple(sorted(blobs)))


def load_archive(path: Path, index: str, platforms: Mapping[str, str]) -> ImageArchive:
    """Read and check every byte; a ValueError says what differs from the candidate set."""
    try:
        return _load(path, index, platforms)
    except (KeyError, TypeError, AttributeError, OSError, tarfile.TarError) as error:
        raise ValueError(f"it is no readable image archive ({type(error).__name__})") from None
