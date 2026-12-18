"""The hub design assets are baked and linked twice (PIPE-PAGES-R099)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
from scripts.connector_hub_assets import HubAssetsError, bake, link_tags, main  # noqa: E402


def _hub(root: Path, *, major: int = 1, tamper: bool = False) -> Path:
    root.mkdir(parents=True)
    files = {"connector.css": b".cx-bar{}", "shell.js": b"//js", "categories.json": b"[]"}
    for name, data in files.items():
        (root / name).write_bytes(data)
    digests = {n: hashlib.sha256(d).hexdigest() for n, d in files.items()}
    (root / "manifest.json").write_text(json.dumps({"major": major, "files": digests}), encoding="utf-8")
    if tamper:
        (root / "connector.css").write_bytes(b".cx-bar{color:red}")
    return root


@pytest.mark.spec("PIPE-PAGES-R099")
def test_the_baked_snapshot_is_linked_before_the_live_set(tmp_path: Path) -> None:
    hub = _hub(tmp_path / "hub")
    assets = tmp_path / "site" / "assets"
    assert main(["--source", str(hub), "--major", "1", "--site-assets", str(assets)]) == 0
    assert (assets / "hub/v1/connector.css").read_bytes() == b".cx-bar{}"
    tags = link_tags(1, prefix="../")
    assert tags.index('href="../assets/hub/v1/connector.css"') < tags.index('href="/assets/hub/v1/connector.css"')
    assert "https://" not in tags


@pytest.mark.spec("PIPE-PAGES-R099")
def test_a_snapshot_that_differs_from_the_manifest_is_refused(tmp_path: Path) -> None:
    hub = _hub(tmp_path / "hub", tamper=True)
    with pytest.raises(HubAssetsError, match="HUB_ASSETS_MISMATCH"):
        bake(str(hub), tmp_path / "out", major=1)


@pytest.mark.spec("PIPE-PAGES-R099")
def test_a_major_the_hub_does_not_publish_or_a_missing_file_is_refused(tmp_path: Path) -> None:
    hub = _hub(tmp_path / "hub", major=2)
    with pytest.raises(HubAssetsError, match="HUB_ASSETS_MISSING"):
        bake(str(hub), tmp_path / "out", major=1)
    with pytest.raises(HubAssetsError, match="HUB_ASSETS_MISSING"):
        bake(str(tmp_path / "nowhere"), tmp_path / "out", major=1)
    assert main(["--source", str(tmp_path / "nowhere"), "--major", "1", "--site-assets", str(tmp_path)]) == 1
