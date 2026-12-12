"""PIPE-PAGES-R020.67 to R020.72: README and site images are themed, labelled and directed in light and dark."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.docs import image_theme as it
from pipelines_hooks.docs.gate_io import sha
from tests.hooks.conftest import Repo
from tests.hooks.docs_support import chrome

LIGHT = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="240" height="80">'
    '<rect id="panel" x="0" y="0" width="240" height="80" fill="#ffffff" stroke="#444444"/>'
    '<rect id="a" x="10" y="20" width="60" height="40" fill="#eeeeee" stroke="#333333"/>'
    '<rect id="b" x="170" y="20" width="60" height="40" fill="#eeeeee" stroke="#333333"/>'
    '<text id="label" x="20" y="45" fill="#111111">A</text>'
    '<line data-edge="ab" data-from="a" data-to="b" x1="70" y1="40" x2="170" y2="40" stroke="#333333" marker-end="url(#h)"/></svg>'
)
DARK = (
    LIGHT.replace("#ffffff", "#0d1117")
    .replace("#eeeeee", "#222222")
    .replace("#111111", "#f0f0f0")
    .replace("#333333", "#cccccc")
    .replace("#444444", "#bbbbbb")
)
SINGLE = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="240" height="80">'
    '<rect id="panel" x="0" y="0" width="240" height="80" fill="#ffffff" data-dark-fill="#0d1117"/>'
    '<text id="label" x="20" y="45" fill="#111111" data-dark-fill="#f0f0f0">A</text></svg>'
)


def declaration(**patch: object) -> dict:
    image = {
        "id": "arch",
        "page": "index.html",
        "alt": "Architecture",
        "mode": "pair",
        "light": "assets/arch-light.svg",
        "dark": "assets/arch-dark.svg",
        "probes": [
            {"id": "t", "kind": "text", "element": "label", "against": "a"},
            {"id": "b", "kind": "boundary", "element": "a", "against": "panel"},
        ],
        "edges": [{"id": "ab", "source": "a", "target": "b"}],
    }
    return {"schema": 1, "documents": ["README.md"], "images": [image | patch]}


def build(tmp_path: Path, decl: dict | None = None, *, light: str = LIGHT, dark: str = DARK) -> Repo:
    repo = Repo(tmp_path / "repo")
    repo.root.mkdir(parents=True)
    repo.git("init", "-q")
    repo.stage(
        {
            it.DECLARATION: json.dumps(decl or declaration()),
            "assets/arch-light.svg": light,
            "assets/arch-dark.svg": dark,
            "README.md": "# Project\n\n![Architecture](assets/arch-light.svg)\n",
        }
    )
    return repo


def site_of(tmp_path: Path, light: str = LIGHT, dark: str = DARK) -> Path:
    site = tmp_path / "site"
    (site / "assets").mkdir(parents=True)
    (site / "assets/arch-light.svg").write_text(light)
    (site / "assets/arch-dark.svg").write_text(dark)
    (site / "index.html").write_text(
        '<!doctype html><body><picture><source srcset="assets/arch-dark.svg" media="(prefers-color-scheme: dark)">'
        '<img src="assets/arch-light.svg" alt="Architecture" width="240" height="80"></picture></body>'
    )
    return site


# spec: PIPE-PAGES-R020.67
def test_image_theme_model(tmp_path: Path) -> None:
    repo = build(tmp_path)
    contract = it.load_contract(repo.root)
    image = contract.images[0]
    assert (
        image.assets == {"light": "assets/arch-light.svg", "dark": "assets/arch-dark.svg"}
        and contract.declaration_digest
    )
    assert image.edges[0].source == "a" and image.probes[0].kind == "text"
    for name, patch in {
        "duplicate-edge": {
            "edges": [{"id": "x", "source": "a", "target": "b"}, {"id": "x", "source": "b", "target": "a"}]
        },
        "self-edge": {"edges": [{"id": "x", "source": "a", "target": "a"}]},
        "no-alt": {"alt": " "},
        "missing-mode": {"dark": None, "light": None, "mode": "pair"},
    }.items():
        decl = declaration()
        decl["images"][0].update({k: v for k, v in patch.items() if v is not None})
        if name == "missing-mode":
            del decl["images"][0]["dark"]
        with pytest.raises(CannotRun):
            it.load_contract(build(tmp_path / name, decl).root)


# spec: PIPE-PAGES-R020.68
def test_image_theme_behavior(tmp_path: Path) -> None:
    assert it.check(build(tmp_path / "ok").root).findings == []
    assert it.contrast((0, 0, 0), (255, 255, 255)) == 21.0
    missing = build(tmp_path / "missing")
    missing.git("rm", "-q", "-f", "assets/arch-dark.svg")
    assert any("dark asset" in f for f in it.check(missing.root).findings)
    invisible = build(tmp_path / "invisible", dark=DARK.replace('fill="#f0f0f0"', 'fill="#222222"'))
    assert any("dark text probe" in f and "below 4.5" in f for f in it.check(invisible.root).findings)
    faint = build(tmp_path / "faint", dark=DARK.replace('stroke="#cccccc"/>', 'stroke="#0f1319"/>', 1))
    assert any("boundary probe" in f for f in it.check(faint.root).findings)
    reversed_edge = build(
        tmp_path / "reversed", dark=DARK.replace('x1="70" y1="40" x2="170" y2="40"', 'x1="170" y1="40" x2="70" y2="40"')
    )
    assert any("edge ab geometry" in f for f in it.check(reversed_edge.root).findings)
    swapped = build(tmp_path / "swapped", light=LIGHT.replace('data-from="a" data-to="b"', 'data-from="b" data-to="a"'))
    assert any("expected a->b" in f for f in it.check(swapped.root).findings)
    unaccounted = build(tmp_path / "unaccounted")
    unaccounted.stage({"README.md": "![Other](assets/other.png)\n![Architecture](assets/arch-light.svg)\n"})
    assert any("assets/other.png is not accounted" in f for f in it.check(unaccounted.root).findings)
    badalt = build(tmp_path / "badalt")
    badalt.stage({"README.md": "![](assets/arch-light.svg)\n"})
    assert any("alt" in f for f in it.check(badalt.root).findings)


# spec: PIPE-PAGES-R020.69
@pytest.mark.browser
def test_image_theme_wiring(tmp_path: Path) -> None:
    from pipelines_hooks.cli import GATES

    root = Path(__file__).resolve().parents[2]
    assert GATES["image-theme"] == "pipelines_hooks.docs.image_theme"
    assert "entry: pipelines-hook image-theme" in (root / ".pre-commit-hooks.yaml").read_text()
    workflow = (root / ".github/workflows/pages_pipeline.yml").read_text()
    assert workflow.index("docs.image_theme") < workflow.index("Upload artifact")
    repo = build(tmp_path)
    assert repo.run("image-theme") == 0
    chrome()  # skips the served proof on a host without a browser
    site = site_of(tmp_path)
    assert repo.run("image-theme", "--site", str(site)) == 0


# spec: PIPE-PAGES-R020.69
def test_the_browser_runs_under_a_scrubbed_allowlist(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The render receives only the allowlisted environment, on any host.

    A fake browser stands in for the real one: planted host variables must
    not reach it, and the render stays bounded.
    """
    dump = tmp_path / "browser-env.txt"
    browser = tmp_path / "fake-browser"
    browser.write_text(
        f"#!/bin/sh\nenv > '{dump}'\necho '<div data-probe=\"{{&quot;loaded&quot;:&quot;yes&quot;}}\"></div>'\n"
    )
    browser.chmod(0o755)
    monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/run/user/1/bus")
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:9")
    monkeypatch.setenv("NO_PROXY", "proxy.invalid")
    probe = it._browse(str(browser), "http://127.0.0.1:1/", "light", tmp_path / "shot.png")
    assert probe["loaded"] == "yes"
    handed = dump.read_text()
    assert "PATH=" in handed
    assert "DBUS_SESSION_BUS_ADDRESS" not in handed
    assert "HTTP_PROXY" not in handed
    assert "NO_PROXY" not in handed


# spec: PIPE-PAGES-R020.70
def test_image_theme_refusal(tmp_path: Path) -> None:
    assert build(tmp_path / "ok").run("image-theme") == 0
    assert build(tmp_path / "bad", dark=DARK.replace('fill="#f0f0f0"', 'fill="#222222"')).run("image-theme") == 1
    missing = build(tmp_path / "missing")
    missing.git("rm", "-q", "-f", "assets/arch-dark.svg")
    assert missing.run("image-theme") == 1
    raster = build(tmp_path / "raster", declaration(light="assets/photo.png", probes=[], edges=[]))
    raster.stage({"assets/photo.png": "not really a png"})
    assert raster.run("image-theme") == 2  # raster content without reviewed render evidence
    colour = build(tmp_path / "colour", dark=DARK.replace('fill="#f0f0f0"', 'fill="url(#g)"'))
    assert colour.run("image-theme") == 2  # an unknown colour is not a pass
    single = build(
        tmp_path / "single",
        {
            "schema": 1,
            "documents": [],
            "images": [{"id": "s", "page": "index.html", "alt": "S", "mode": "single", "asset": "assets/s.svg"}],
        },
    )
    single.stage({"assets/s.svg": SINGLE})
    assert single.run("image-theme") == 2  # a single asset needs positive evidence for both modes
    single_ok = declaration(
        id="s",
        alt="S",
        mode="single",
        asset="assets/s.svg",
        probes=[{"id": "t", "kind": "text", "element": "label", "against": "panel"}],
        edges=[],
    )
    for key in ("light", "dark"):
        del single_ok["images"][0][key]
    single_ok["documents"] = []
    ok = build(tmp_path / "single-ok", single_ok)
    ok.stage({"assets/s.svg": SINGLE})
    assert ok.run("image-theme") == 0
    ok.stage({"assets/s.svg": SINGLE.replace('data-dark-fill="#f0f0f0"', 'data-dark-fill="#0d1117"')})
    assert ok.run("image-theme") == 1  # the dark mode of the single asset is invisible
    site = site_of(tmp_path / "x")
    assert (
        build(tmp_path / "nobrowser").run(
            "image-theme", "--receipt", str(tmp_path / "missing.json"), "--site", str(site)
        )
        == 2
    )
    unreadable = build(tmp_path / "nosite")
    assert unreadable.run("image-theme", "--receipt", str(tmp_path / "missing.json")) == 2
    undeclared = build(tmp_path / "undeclared")
    undeclared.git("rm", "-q", "--cached", it.DECLARATION)
    assert undeclared.run("image-theme") == 2


# spec: PIPE-PAGES-R020.71
@pytest.mark.browser
def test_image_theme_evidence(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    chrome()
    repo = build(tmp_path)
    site = site_of(tmp_path)
    capsys.readouterr()
    receipt = tmp_path / "receipt.json"
    assert repo.run("image-theme", "--site", str(site), "--write-receipt", str(receipt)) == 0
    out = capsys.readouterr().out
    for mode, src in (("light", "assets/arch-light.svg"), ("dark", "assets/arch-dark.svg")):
        assert (
            f"render image=arch mode={mode} page=index.html currentSrc=/{src} loaded=yes geometry=240x80 alt='Architecture' screenshot="
            in out
        )
        assert f"probe image=arch mode={mode} id=t kind=text contrast=" in out
        assert f"edge image=arch mode={mode} id=ab source=a target=b geometry=ok" in out
        assert (
            f"inventory image=arch mode={mode} asset=assets/arch-{mode}.svg digest={sha(LIGHT if mode == 'light' else DARK)}"
            in out
        )
    saved = json.loads(receipt.read_text())
    assert {(r["image"], r["mode"]) for r in saved["records"]} == {("arch", "light"), ("arch", "dark")}
    assert (
        saved["bind"]["site"]
        and saved["bind"]["declaration"]
        and set(saved["bind"]["assets"]) == {"assets/arch-light.svg", "assets/arch-dark.svg"}
    )
    # the failure carries the exact location and reason
    bad = build(tmp_path / "bad", dark=DARK.replace('fill="#f0f0f0"', 'fill="#222222"'))
    capsys.readouterr()
    assert bad.run("image-theme") == 1
    failure = capsys.readouterr().out
    assert "assets/arch-dark.svg:" in failure and "dark text probe t contrast" in failure
    raster = declaration(light="assets/photo.png", dark="assets/photo-dark.png", probes=[], edges=[])
    photo = build(tmp_path / "photo", raster)
    review = {"light": {"scope": "full frame", "digest": sha("L")}, "dark": {"scope": "full frame", "digest": sha("D")}}
    raster["images"][0]["review"] = review
    photo.stage(
        {
            "README.md": "![Architecture](assets/photo.png)\n",
            it.DECLARATION: json.dumps(raster),
            "assets/photo.png": "L",
            "assets/photo-dark.png": "D",
        }
    )
    capsys.readouterr()
    assert photo.run("image-theme") == 0
    assert "review image=arch mode=dark scope=full frame digest=" in capsys.readouterr().out


# spec: PIPE-PAGES-R020.72
@pytest.mark.browser
def test_image_theme_cli(tmp_path: Path) -> None:
    chrome()
    repo = build(tmp_path)

    def cli(fixture: Repo, *args: str) -> int:
        return subprocess.run(
            [sys.executable, "-m", "pipelines_hooks", "image-theme", "--root", str(fixture.root), *args],
            capture_output=True,
            text=True,
        ).returncode

    site = site_of(tmp_path)
    receipt = tmp_path / "r.json"
    assert cli(repo, "--site", str(site), "--write-receipt", str(receipt)) == 0
    records = json.loads(receipt.read_text())["records"]
    assert len(records) == 2 and all(r["loaded"] and r["found"] for r in records)
    assert {r["mode"]: r["current_src"] for r in records} == {
        "light": "/assets/arch-light.svg",
        "dark": "/assets/arch-dark.svg",
    }
    assert cli(repo, "--site", str(site), "--receipt", str(receipt)) == 0
    # delete the dark source in the built site: the browser fails to load it
    (site / "assets/arch-dark.svg").unlink()
    assert cli(repo, "--site", str(site)) == 1
    assert cli(repo, "--site", str(site), "--receipt", str(receipt)) == 2  # artifact changed since the receipt: stale
    (site / "assets/arch-dark.svg").write_text(DARK)
    assert cli(repo, "--site", str(site)) == 0
    # a label that matches its background
    assert cli(build(tmp_path / "label", dark=DARK.replace('fill="#f0f0f0"', 'fill="#222222"'))) == 1
    # a reversed edge, independently
    assert (
        cli(
            build(
                tmp_path / "edge",
                dark=DARK.replace('x1="70" y1="40" x2="170" y2="40"', 'x1="170" y1="40" x2="70" y2="40"'),
            )
        )
        == 1
    )
    # repaired
    assert cli(build(tmp_path / "fixed")) == 0
    # a stale asset digest in the snapshot also invalidates the receipt
    repo.stage({"assets/arch-light.svg": LIGHT.replace("#111111", "#101010")})
    assert cli(repo, "--site", str(site), "--receipt", str(receipt)) == 2
