"""Canopy declutter: the dependency lens, no filler text, the row chain and the phone outline (PIPE-PAGES-R108, R110 and R125 to R127)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
from canopy_browser import NEEDS_BROWSER, PREFIX, build_site, drive, node_of, payload, serve  # noqa: E402

WAIT = "const wait=(ms)=>new Promise(r=>setTimeout(r,ms));\n"


def _run(monkeypatch, tmp_path: Path, script: str, **kw) -> dict:
    site = build_site(monkeypatch, tmp_path)
    with serve(site) as url:
        return drive(tmp_path, url, WAIT + script, **kw)


@NEEDS_BROWSER
@pytest.mark.spec("PIPE-PAGES-R125")
def test_the_dependency_view_draws_selected_connections_only_until_asked(monkeypatch, tmp_path: Path) -> None:
    site = build_site(monkeypatch, tmp_path)
    target = node_of(site, f"{PREFIX}-R030")
    script = f"""
      document.querySelector('#modes button[data-mode="dependency"]').click(); await wait(500);
      const none=__arch.depSegs.length, text=document.getElementById('modelegend').textContent, total=(PAYLOAD.tree.deps||[]).length;
      __arch.go({json.dumps(target)}); await wait(1500);
      const selectedOnly=__arch.depSegs.length;
      document.querySelector('#modelegend button').click(); await wait(500);
      const all=__arch.depSegs.length, label=document.querySelector('#modelegend button').textContent;
      return {{none,text,total,selectedOnly,all,label}};"""
    with serve(site) as url:
        got = drive(tmp_path, url, WAIT + script)
    assert got["total"] > 0 and got["none"] == 0
    assert f"{got['total']} connections" in got["text"]
    assert 0 < got["selectedOnly"] <= got["total"]
    assert got["all"] == got["total"] and got["label"] == "Draw selected only"


@NEEDS_BROWSER
@pytest.mark.spec("PIPE-PAGES-R126")
def test_a_declared_part_carries_no_filler_text_and_the_build_counts_the_gap(monkeypatch, tmp_path: Path) -> None:
    site = build_site(monkeypatch, tmp_path)
    data = payload(site)
    declared = []

    def walk(n: dict) -> None:
        if n["role"] == "declared spec part":
            declared.append(n)
        for c in n["children"]:
            walk(c)

    walk(data["tree"])
    assert declared and all(n["description"] == "" for n in declared)
    assert "declared by its specs" not in json.dumps(data)
    parts = data["meta"]["parts"]
    assert parts["without_text"] >= len(declared) and parts["authored"] > 0
    with serve(site) as url:
        got = drive(
            tmp_path,
            url,
            WAIT
            + f"__arch.go({json.dumps(declared[0]['id'])}); await wait(1200); return document.getElementById('panel').textContent;",
        )
    assert "No description is written for this part yet" in got


@NEEDS_BROWSER
@pytest.mark.spec("PIPE-PAGES-R127")
def test_the_row_drawer_opens_with_the_five_line_chain(monkeypatch, tmp_path: Path) -> None:
    script = f"""
      __arch.openDrawer({json.dumps(PREFIX + "-R030")}); await wait(1500);
      const items=[...document.querySelectorAll('#drawer .chain li')].map(li=>li.textContent);
      const btn=[...document.querySelectorAll('#drawer button')].map(b=>b.textContent);
      return {{items,btn}};"""
    got = _run(monkeypatch, tmp_path, script)
    assert len(got["items"]) == 5
    assert got["items"][0].startswith("Requirement: written in specs/")
    assert got["items"][2] == "Tests: none bound" and got["items"][3] == "Landing: not landed"
    assert got["items"][4].startswith("Status: SPECIFIED, computed")
    assert "Show its part on the map" in got["btn"]


@NEEDS_BROWSER
@pytest.mark.spec("PIPE-PAGES-R108")
def test_a_flow_plays_step_by_step_and_levels_are_named(monkeypatch, tmp_path: Path) -> None:
    script = """
      const eyebrow=document.querySelector('#panel .eyebrow').textContent;
      const sel=document.getElementById('flowsel'), opts=[...sel.options].map(o=>o.value).filter(Boolean);
      sel.value=opts[0]; sel.dispatchEvent(new Event('change')); await wait(800);
      const first=document.getElementById('flowpanel').textContent;
      const next=[...document.querySelectorAll('#flowpanel button')].find(b=>b.textContent==='Next'); next.click(); await wait(500);
      const second=document.getElementById('flowpanel').textContent;
      [...document.querySelectorAll('#flowpanel button')].find(b=>b.textContent==='Close').click(); await wait(200);
      return {opts,first,second,hidden:document.getElementById('flowpanel').hidden,eyebrow};"""
    got = _run(monkeypatch, tmp_path, script)
    assert len(got["opts"]) >= 4 and "Step 1 of" in got["first"] and "Step 2 of" in got["second"]
    assert got["hidden"] is True
    assert "Context (level 0)" in got["eyebrow"]


@NEEDS_BROWSER
@pytest.mark.spec("PIPE-PAGES-R110")
def test_the_phone_opens_on_the_outline_and_stays_under_six_screens(monkeypatch, tmp_path: Path) -> None:
    script = """
      const q=(s)=>document.querySelector(s);
      const outline=!q('#outline').hidden, canvasHidden=q('#wrap').hidden, height=document.documentElement.scrollHeight;
      const small=[...document.querySelectorAll('button,a,summary,select,input')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&r.height<44&&getComputedStyle(e).visibility!=='hidden'}).map(e=>e.id||e.textContent.slice(0,20));
      const first=q('#outline details summary'); first.click(); await wait(300);
      const open=q('#outline details .ob button'); const label=open&&open.textContent; if(open) open.click(); await wait(800);
      return {outline,canvasHidden,height,small,label,afterOutline:q('#outline').hidden,afterCanvas:q('#wrap').hidden,overflow:document.documentElement.scrollWidth>innerWidth};"""
    got = _run(monkeypatch, tmp_path, script, viewport="390x844")
    assert got["outline"] and got["canvasHidden"]
    assert got["height"] <= 6 * 844, got["height"]
    assert got["small"] == [], got["small"]
    assert got["label"] == "Show on the map"
    assert got["afterOutline"] is True and got["afterCanvas"] is False
    assert not got["overflow"]
