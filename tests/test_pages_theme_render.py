"""Hot-path render proof: both generated Pages surfaces inside every viewport.

The test builds the spec-delivery dashboard and the Canopy explorer offline
from fixtures (the suite's pinned-token seam serves the fabricated package),
then opens both pages as local files with the network blocked in the browser
and drives headless Chrome at 1024x768, 2560x1440, 390x844 and 360x800 in
both themes. Chrome clamps its window width at 500 css px, so the measurement
runs inside an iframe sized to the true viewport and reports through
``postMessage``; the same wrapper carries the CI screenshot. Screenshots land
under build/render-shots/ — an artifact directory, never committed.

The touch-target measurement counts controls (navigation, buttons, summaries,
form fields, table-card links), not prose links inside paragraphs: content
links in running text are reading material, and the surface's controls are
what the phone contract sizes. Elements outside the viewport horizontally
(an off-screen skip link) and hit areas inside the SVG diagram are not
controls either.

The Canopy build needs the pinned layout engine, so the test carries the
same layout skip the explorer tests use; the visual validation workflow
installs the engine, runs this module and retains the pixels as artifacts.
"""

from __future__ import annotations

import html as html_mod
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "build" / "render-shots"

VIEWPORTS = (
    ("1024x768", 1024, 768),
    ("2560x1440", 2560, 1440),
    ("390x844", 390, 844),
    ("360x800", 360, 800),
)

# The smallest label the Canopy template declares (PIPE-PAGES-R071.3 scopes
# Canopy to colour only, so its type scale is proved against itself).
CANOPY_FONT_FLOOR = 10.0

PROBE = """<script>
(function(){
  function measure(){
    var out={errors:[]};
    try{
      var cs=getComputedStyle(document.documentElement);
      out.vars={};
      var names=['--background','--foreground','--text-meta','--sheet','--surface','--fg'];
      for(var i=0;i<names.length;i++){out.vars[names[i]]=cs.getPropertyValue(names[i]).trim();}
      out.scrollWidth=document.documentElement.scrollWidth;
      out.innerWidth=window.innerWidth;
      out.theme=document.documentElement.getAttribute('data-theme')||'light';
      var min=Infinity;
      var all=document.querySelectorAll('body *');
      for(var a2=0;a2<all.length;a2++){
        var el=all[a2];
        var st=getComputedStyle(el);
        if(st.display==='none'||st.visibility==='hidden')continue;
        var r=el.getBoundingClientRect();
        if(!r.width&&!r.height)continue;
        var hasText=false;
        for(var j=0;j<el.childNodes.length;j++){
          var n=el.childNodes[j];
          if(n.nodeType===3&&n.textContent.trim())hasText=true;
        }
        if(!hasText)continue;
        var fs=parseFloat(st.fontSize);
        if(fs<min)min=fs;
      }
      out.minFont=min===Infinity?null:min;
      var target=Infinity,count=0;
      var acts=document.querySelectorAll('nav a,button,summary,input,select,.scroll tbody a');
      for(var k=0;k<acts.length;k++){
        var el2=acts[k];
        if(el2.closest('svg'))continue;
        var st2=getComputedStyle(el2);
        if(st2.display==='none'||st2.visibility==='hidden')continue;
        var ra=el2.getBoundingClientRect();
        if(!ra.width&&!ra.height)continue;
        if(ra.right<=0||ra.left>=window.innerWidth)continue;
        count++;
        var size=Math.min(ra.width,ra.height);
        if(size<target)target=size;
      }
      out.minTarget=count?target:null;
      out.targetCount=count;
      var lefts={};
      var stacked=document.querySelectorAll('.panel,.canvas');
      for(var p=0;p<stacked.length;p++){
        var st3=getComputedStyle(stacked[p]);
        if(st3.display==='none')continue;
        lefts[Math.round(stacked[p].getBoundingClientRect().left)]=1;
      }
      out.leftCount=Object.keys(lefts).length;
      var grid=document.querySelector('.sheet');
      out.gridTracks=grid?getComputedStyle(grid).gridTemplateColumns.split(' ').filter(Boolean).length:0;
      var cv=document.querySelector('.canvas');
      out.canvasWidth=cv?cv.getBoundingClientRect().width:0;
    }catch(e){out.errors.push(String(e));}
    parent.postMessage(JSON.stringify(out),'*');
  }
  setTimeout(measure,400);
})();
</script>"""


def _chrome() -> str | None:
    import glob

    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    for pattern in (
        "/opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell",
        str(
            Path.home()
            / ".cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"
        ),
    ):
        found = sorted(glob.glob(pattern))
        if found:
            return found[-1]
    return None


_CHROME = _chrome()

_NEEDS_LAYOUT = pytest.mark.skipif(
    shutil.which("node") is None or not (ROOT / "scripts/architecture_explorer/node_modules/elkjs").exists(),
    reason="layout engine not installed",
)


def _dashboard_page(directory: Path, monkeypatch) -> Path:
    """The dashboard built through its ``main()`` entry point, offline."""
    from scripts import spec_dashboard

    monkeypatch.setattr(spec_dashboard, "git", lambda root, *args: b"0" * 40)
    monkeypatch.setattr(
        spec_dashboard,
        "github_snapshot",
        lambda repo, token, opener=None: {
            "issues": {"available": False, "error": "offline"},
            "pull_requests": {"available": False, "error": "offline"},
        },
    )
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    root = directory / "repo"
    for spec_id in ("DEMO-PAGES-R071", "DEMO-PAGES-R072"):
        spec = root / "specs" / spec_id.lower()
        spec.mkdir(parents=True)
        (spec / "status.json").write_text(
            json.dumps({"spec_id": spec_id, "delivery_state": "SPECIFIED"}), encoding="utf-8"
        )
    (root / "cfg.json").write_text(
        json.dumps({"version": 1, "sources": [{"glob": "specs/*/status.json"}]}), encoding="utf-8"
    )
    directory.mkdir(parents=True, exist_ok=True)
    assert (
        spec_dashboard.main(
            ["--root", str(root), "--config", "cfg.json", "--output", "site", "--repository", "fixture/repo"]
        )
        == 0
    )
    return root / "site" / "index.html"


def _canopy_page(directory: Path, monkeypatch) -> Path:
    """The Canopy explorer built through its ``main()`` entry point, offline."""
    from scripts.architecture_explorer import build as explorer
    from scripts.architecture_explorer.sources import Snapshot

    rows = {
        "scion-sdk": [
            {
                "id": "SCION-CONNECTOR-CONTROL-R030",
                "title": "SDK provides GraphQL introspection context helpers",
                "status": "SPECIFIED",
                "repo": "scion-sdk",
                "family": "scion-connector-control",
                "text": "row",
                "req": "row",
            }
        ]
    }
    monkeypatch.setattr(
        explorer,
        "load_all",
        lambda registry, mode, workspace=None, workers=12: [
            Snapshot(repo=e["name"], slug=e["slug"], head="h", rows=rows.get(e["name"], []), aliases={})
            for e in registry
        ],
    )
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    directory.mkdir(parents=True, exist_ok=True)
    page = directory / "canopy.html"
    assert explorer.main(["--mode", "github", "--page", str(page)]) == 0
    return page


def _dark_copy(page: Path) -> Path:
    text = page.read_text(encoding="utf-8")
    dark = text.replace('<html lang="en">', '<html lang="en" data-theme="dark">', 1)
    assert dark != text, f"{page.name} carries no html element to theme"
    copy = page.with_name(page.stem + ".dark" + page.suffix)
    copy.write_text(dark, encoding="utf-8")
    return copy


def _run(chrome: str, url: str, size: tuple[int, int], *, dump: bool, shot: Path | None) -> str:
    cmd = [
        chrome,
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--allow-file-access-from-files",
        "--host-resolver-rules=MAP * ~NOTFOUND",
        f"--window-size={size[0]},{size[1]}",
        "--virtual-time-budget=8000",
        "--hide-scrollbars",
    ]
    if dump:
        cmd.append("--dump-dom")
    if shot is not None:
        shot.parent.mkdir(parents=True, exist_ok=True)
        cmd.append(f"--screenshot={shot}")
    cmd.append(url)
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=True)
    return result.stdout


def _wrapper(page: Path, width: int, height: int) -> Path:
    """The probed page inside a viewport-sized iframe plus the report bridge.

    Chrome clamps ``--window-size`` at 500 css px, so the phone viewports are
    proved inside an iframe at the true size; the iframe's own
    ``innerWidth`` is what the page lays out against.
    """
    probed = page.with_name(page.stem + ".probe" + page.suffix)
    probed.write_text(page.read_text(encoding="utf-8").replace("</body>", PROBE + "</body>"), encoding="utf-8")
    wrap = page.with_name(page.stem + ".wrap" + page.suffix)
    wrap.write_text(
        '<!doctype html><html><body style="margin:0">'
        f'<iframe src="{probed.name}" style="width:{width}px;height:{height}px;border:0"></iframe>'
        "<script>addEventListener('message',function(e){"
        "var pre=document.createElement('pre');pre.id='probe';pre.textContent=e.data;"
        "document.body.appendChild(pre);});</script>"
        "</body></html>",
        encoding="utf-8",
    )
    return wrap


def _probe(page: Path, width: int, height: int) -> dict:
    wrap = _wrapper(page, width, height)
    out = _run(
        _CHROME,
        wrap.as_uri(),
        (max(500, width), max(757, height)),
        dump=True,
        shot=None,
    )
    start = out.find('<pre id="probe">')
    assert start != -1, "the page carried no probe output"
    start += len('<pre id="probe">')
    end = out.find("</pre>", start)
    payload = json.loads(html_mod.unescape(out[start:end]))
    assert not payload["errors"], payload["errors"]
    return payload


def _meta_px(meta: str) -> float:
    value = meta.strip()
    assert value.endswith("rem"), f"the token meta size is not a rem: {meta!r}"
    return float(value[:-3]) * 16


# spec: PIPE-PAGES-R071.6
@pytest.mark.skipif(_CHROME is None, reason="no headless Chrome available")
@_NEEDS_LAYOUT
def test_dashboard_and_canopy_render_within_every_viewport(tmp_path, monkeypatch):
    dash = _dashboard_page(tmp_path / "dashboard", monkeypatch)
    canopy = _canopy_page(tmp_path / "canopy", monkeypatch)
    surfaces = (("dashboard", dash), ("canopy", canopy))

    for name, page in surfaces:
        _dark_copy(page)

    light_at_1024 = {}
    for name, page in surfaces:
        for label, width, height in VIEWPORTS:
            for theme, target in (("", page), (".dark", page.with_name(page.stem + ".dark" + page.suffix))):
                payload = _probe(target, width, height)
                where = f"{name} at {label} ({theme or 'light'})"
                # No horizontal overflow at any viewport, in either theme.
                assert payload["scrollWidth"] <= payload["innerWidth"], where
                # The token variables resolve on the root.
                if name == "dashboard":
                    assert payload["vars"]["--background"], where
                    assert payload["vars"]["--foreground"], where
                    assert payload["vars"]["--text-meta"], where
                else:
                    assert payload["vars"]["--sheet"], where
                    assert payload["vars"]["--surface"], where
                    assert payload["vars"]["--fg"], where
                # Readable type: the dashboard against the package meta size,
                # Canopy against the template's smallest declared label.
                if payload["minFont"] is not None:
                    floor = _meta_px(payload["vars"]["--text-meta"]) if name == "dashboard" else CANOPY_FONT_FLOOR
                    assert payload["minFont"] >= floor - 0.5, where
                # Phone widths: one column, comfortable touch targets.
                if width <= 390:
                    assert payload["leftCount"] == 1, where
                    if payload["targetCount"]:
                        assert payload["minTarget"] >= 43.5, where
                # The wide viewport uses the width.
                if width >= 2560:
                    if name == "dashboard":
                        assert payload["gridTracks"] >= 6, where
                        assert payload["leftCount"] >= 2, where
                    else:
                        assert payload["leftCount"] == 2, where
                        assert payload["canvasWidth"] >= 0.7 * payload["innerWidth"], where
                if label == "1024x768":
                    light_at_1024[(name, theme)] = payload
        # The dark theme really resolves different tokens.
        where = f"{name} theme switch"
        key = "--background" if name == "dashboard" else "--surface"
        light = light_at_1024[(name, "")]
        dark = light_at_1024[(name, ".dark")]
        assert light["vars"][key] != dark["vars"][key], where
        assert dark["theme"] == "dark", where
        # Screenshots are CI artifacts: written, never committed.
        for label, width, height in VIEWPORTS:
            _run(
                _CHROME,
                _wrapper(page, width, height).as_uri(),
                (max(500, width), max(757, height)),
                dump=False,
                shot=SHOTS / f"{name}-{label}.png",
            )


# spec: PIPE-PAGES-R071.6
def test_screenshots_stay_out_of_the_repository():
    assert "build/" in (ROOT / ".gitignore").read_text(encoding="utf-8")


# spec: PIPE-PAGES-R071.6
def test_the_visual_workflow_runs_the_proof_and_retains_its_pixels():
    """The screenshots are CI artifacts: the visual workflow runs the proof
    (with the layout engine installed) and keeps the pixels, never the tree."""
    workflow = (ROOT / ".github/workflows/architecture_visual.yml").read_text(encoding="utf-8")
    assert "tests/test_pages_theme_render.py" in workflow
    assert "path: build/render-shots/" in workflow
    assert "npm ci --prefix scripts/architecture_explorer" in workflow
