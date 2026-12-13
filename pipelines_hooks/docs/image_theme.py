"""image-theme: every README and site image is legible, and every diagram arrow points the right way, in light and dark.

Declared in ``.config/image-theme.json``: the documents whose images are inventoried, the image set
(a light/dark ``pair`` of assets or one declared dual-theme ``single`` asset), alt text, declared
contrast probes (text 4.5:1, meaningful non-text boundary 3:1: local policy, not a certification),
semantic diagram edges and, for raster content, scoped reviewed render evidence.  The static pass reads
the staged Git snapshot only.  ``--site DIR`` additionally serves the built site on loopback and renders
each declared page in a real browser under ``prefers-color-scheme`` light then dark, recording the chosen
source, load status, geometry, alt text and a screenshot digest per image and mode (``--write-receipt``).
``--receipt FILE`` consumes such a receipt; a receipt whose declaration, asset or artifact digests no
longer match is stale (exit 2).  Missing evidence is never a pass: an unavailable browser, an image kind
that cannot be analysed or an unknown colour is :class:`CannotRun`.
"""

from __future__ import annotations

import argparse
import functools
import glob
import hashlib
import http.server
import json
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

from pipelines_hooks.core.errors import CannotRun
from pipelines_hooks.core.gitenv import repo_root
from pipelines_hooks.core.settings import process_environment
from pipelines_hooks.docs.gate_io import Result, finish, line_of, load_json, read, require, safe_path, sha, strict_keys

GATE = "image-theme"
DECLARATION = ".config/image-theme.json"
MODES = ("light", "dark")
TEXT_CONTRAST = 4.5
BOUNDARY_CONTRAST = 3.0
_NAMED = {"white": "#ffffff", "black": "#000000"}
_MD_IMG = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<src>[^)\s]+)")
_HTML_IMG = re.compile(r"<img\b[^>]*?>", re.I)
_ATTR = re.compile(r"""(\w[\w-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_VECTOR = (".svg",)
_HARNESS = "/__image_theme_harness__.html"
_PROBE_JS = """<!doctype html><meta charset=utf-8><body style="margin:0"><iframe id=f style="width:1200px;height:900px;border:0"></iframe><script>
const p=new URLSearchParams(location.search).get('page');const f=document.getElementById('f');
f.addEventListener('load',()=>{const finish=()=>{const d=f.contentDocument;const out={dark:matchMedia('(prefers-color-scheme: dark)').matches,
imgs:[...d.images].map(i=>{const r=i.getBoundingClientRect();return{src:i.getAttribute('src')||'',currentSrc:i.currentSrc,alt:i.alt,
loaded:i.complete&&i.naturalWidth>0,width:Math.round(r.width),height:Math.round(r.height)}})};
document.body.setAttribute('data-probe',JSON.stringify(out))};setTimeout(finish,300)});f.src=p;</script>"""

#: The environment a browser render receives, and nothing else: an allowlist
#: keeps host variables (a session bus, a proxy, a display) from reaching the
#: browser, so the check is bounded and the same on any host. The Windows
#: names are kept when the host carries them.
BROWSER_ENV_ALLOWLIST = frozenset(
    {
        "PATH",
        "HOME",
        "TMPDIR",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "XDG_CONFIG_HOME",
        "XDG_CACHE_HOME",
        "XDG_DATA_HOME",
        "XDG_RUNTIME_DIR",
        "SYSTEMROOT",
        "SYSTEMDRIVE",
        "COMSPEC",
    }
)


@dataclass(frozen=True)
class Probe:
    id: str
    kind: str
    element: str
    against: str


@dataclass(frozen=True)
class Edge:
    id: str
    source: str
    target: str


@dataclass(frozen=True)
class ThemeImage:
    id: str
    page: str
    alt: str
    mode: str
    assets: dict[str, str]
    served: dict[str, str]
    probes: tuple[Probe, ...]
    edges: tuple[Edge, ...]
    review: dict[str, dict[str, str]]


@dataclass(frozen=True)
class ThemeImageContract:
    """The complete image inventory: documents, images with their theme assets, probes, edges and exclusions."""

    documents: tuple[str, ...]
    images: tuple[ThemeImage, ...]
    exclude: dict[str, str]
    declaration_digest: str


def load_contract(root: Path) -> ThemeImageContract:
    data, raw = load_json(GATE, root, DECLARATION)
    data = strict_keys(
        GATE, DECLARATION, data, {"schema", "documents", "images", "exclude"}, {"schema", "documents", "images"}
    )
    if data["schema"] != 1:
        raise CannotRun(f"{GATE}: unsupported declaration schema")
    images: list[ThemeImage] = []
    seen: set[str] = set()
    for entry in data["images"]:
        e = strict_keys(
            GATE,
            "image",
            entry,
            {"id", "page", "alt", "mode", "light", "dark", "asset", "served", "probes", "edges", "review"},
            {"id", "page", "alt", "mode"},
        )
        if e["id"] in seen:
            raise CannotRun(f"{GATE}: image id {e['id']!r} is declared twice")
        seen.add(e["id"])
        if not e["alt"].strip():
            raise CannotRun(f"{GATE}: image {e['id']} declares no alt text")
        if e["mode"] == "pair":
            if not (e.get("light") and e.get("dark")) or "asset" in e:
                raise CannotRun(f"{GATE}: pair image {e['id']} must declare light and dark assets only")
            assets = {"light": safe_path(GATE, e["light"]), "dark": safe_path(GATE, e["dark"])}
        elif e["mode"] == "single":
            if not e.get("asset") or "light" in e or "dark" in e:
                raise CannotRun(f"{GATE}: single image {e['id']} must declare exactly one asset")
            assets = {"light": safe_path(GATE, e["asset"]), "dark": safe_path(GATE, e["asset"])}
        else:
            raise CannotRun(f"{GATE}: image {e['id']} has unsupported mode {e['mode']!r}")
        served = {m: safe_path(GATE, p) for m, p in (e.get("served") or assets).items()}
        if set(served) != set(MODES):
            raise CannotRun(f"{GATE}: image {e['id']} served paths must name light and dark")
        probes = tuple(
            Probe(
                **strict_keys(
                    GATE, "probe", p, {"id", "kind", "element", "against"}, {"id", "kind", "element", "against"}
                )
            )
            for p in e.get("probes", [])
        )
        if any(p.kind not in {"text", "boundary"} for p in probes):
            raise CannotRun(f"{GATE}: image {e['id']} has an unsupported probe kind")
        edges = tuple(
            Edge(**strict_keys(GATE, "edge", d, {"id", "source", "target"}, {"id", "source", "target"}))
            for d in e.get("edges", [])
        )
        ids = [d.id for d in edges]
        if len(set(ids)) != len(ids) or any(d.source == d.target for d in edges):
            raise CannotRun(f"{GATE}: image {e['id']} has an ambiguous diagram edge identity")
        images.append(
            ThemeImage(
                e["id"],
                safe_path(GATE, e["page"]),
                e["alt"],
                e["mode"],
                assets,
                served,
                probes,
                edges,
                e.get("review", {}),
            )
        )
    exclude = {
        x["src"]: x["reason"]
        for x in (
            strict_keys(GATE, "exclude", x, {"src", "reason"}, {"src", "reason"}) for x in data.get("exclude", [])
        )
    }
    return ThemeImageContract(tuple(safe_path(GATE, d) for d in data["documents"]), tuple(images), exclude, sha(raw))


# --- static inventory and asset checks ------------------------------------------------------------


def discover(root: Path, document: str) -> list[tuple[int, str, str]]:
    """``(line, src, alt)`` of each markdown or HTML image in a snapshot document."""
    text = require(GATE, root, document).decode("utf-8", errors="replace")
    found = [(text[: m.start()].count("\n") + 1, m["src"], m["alt"]) for m in _MD_IMG.finditer(text)]
    for m in _HTML_IMG.finditer(text):
        attrs = {a: b or c for a, b, c in _ATTR.findall(m[0])}
        found.append((text[: m.start()].count("\n") + 1, attrs.get("src", ""), attrs.get("alt", "")))
    return found


def _resolve(document: str, src: str) -> str:
    return posixpath.normpath(posixpath.join(posixpath.dirname(document), unquote(urlparse(src).path)))


def _hex(value: str | None, where: str) -> tuple[int, int, int]:
    value = _NAMED.get((value or "").strip().lower(), (value or "").strip())
    m = re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", value)
    if m is None:
        raise CannotRun(f"{GATE}: {where} has an unknown or missing colour {value!r}")
    h = m[1] if len(m[1]) == 6 else "".join(c * 2 for c in m[1])
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def contrast(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    def lum(c: tuple[int, int, int]) -> float:
        r, g, bl = (x / 255 for x in c)
        f = lambda v: v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4  # noqa: E731
        return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(bl)

    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return round((hi + 0.05) / (lo + 0.05), 2)


def _svg(path: str, raw: bytes) -> tuple[dict[str, ET.Element], list[ET.Element]]:
    try:
        tree = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise CannotRun(f"{GATE}: {path} is not parseable SVG: {exc}") from exc
    nodes: dict[str, ET.Element] = {}
    for el in tree.iter():
        el.tag = el.tag.rsplit("}", 1)[-1]
        if "id" in el.attrib:
            nodes[el.attrib["id"]] = el
    return nodes, list(tree.iter())


def _paint(el: ET.Element, prop: str, mode: str, single: bool, where: str) -> tuple[int, int, int]:
    style = dict(p.split(":", 1) for p in el.attrib.get("style", "").split(";") if ":" in p)
    value = style.get(prop) or el.attrib.get(prop)
    if single and mode == "dark":
        value = el.attrib.get(f"data-dark-{prop}") or value
    return _hex(value, where)


def check_asset(root: Path, image: ThemeImage, mode: str, result: Result) -> None:
    path = image.assets[mode]
    decl = f"{DECLARATION}:{line_of(require(GATE, root, DECLARATION).decode(), f'"{image.id}"')}"
    raw = read(root, path)
    if raw is None:
        result.findings.append(f"{decl}: image {image.id} {mode} asset {path} is missing from the snapshot")
        return
    single = image.mode == "single"
    if not path.lower().endswith(_VECTOR):
        review = image.review.get(mode)
        if not review or review.get("digest") != sha(raw) or not review.get("scope"):
            raise CannotRun(
                f"{GATE}: {path} is not analysable vector content and image {image.id} carries no reviewed "
                f"{mode} render evidence bound to its digest"
            )
        result.lines.append(f"review image={image.id} mode={mode} scope={review['scope']} digest={review['digest']}")
        return
    nodes, elements = _svg(path, raw)
    text = raw.decode("utf-8", errors="replace")
    where = f"{path}:"
    if single and not image.probes:
        raise CannotRun(f"{GATE}: single asset {path} has no probe giving positive evidence for {mode}")
    for probe in image.probes:
        fg, bg = nodes.get(probe.element), nodes.get(probe.against)
        line = line_of(text, f'id="{probe.element}"')
        if fg is None or bg is None:
            result.findings.append(f"{where}{line}: probe {probe.id} names an element that is absent from the asset")
            continue
        if probe.kind == "text":
            ratio = contrast(
                _paint(fg, "fill", mode, single, f"{path} {probe.element}"),
                _paint(bg, "fill", mode, single, f"{path} {probe.against}"),
            )
            limit = TEXT_CONTRAST
        else:
            ratio = contrast(
                _paint(fg, "stroke", mode, single, f"{path} {probe.element}"),
                _paint(bg, "fill", mode, single, f"{path} {probe.against}"),
            )
            limit = BOUNDARY_CONTRAST
        result.lines.append(
            f"probe image={image.id} mode={mode} id={probe.id} kind={probe.kind} contrast={ratio} threshold={limit}"
        )
        if ratio < limit:
            result.findings.append(
                f"{where}{line}: {mode} {probe.kind} probe {probe.id} contrast {ratio}:1 is below {limit}:1 ({probe.element} on {probe.against})"
            )
    for edge in image.edges:
        found = [e for e in elements if e.attrib.get("data-edge") == edge.id]
        if len(found) != 1:
            raise CannotRun(f"{GATE}: {path} has {len(found)} elements for edge {edge.id}; the identity is ambiguous")
        el = found[0]
        line = line_of(text, f'data-edge="{edge.id}"')
        if (el.attrib.get("data-from"), el.attrib.get("data-to")) != (edge.source, edge.target):
            result.findings.append(
                f"{where}{line}: edge {edge.id} declares {el.attrib.get('data-from')}->{el.attrib.get('data-to')}, expected {edge.source}->{edge.target}"
            )
        tail, head = _ends(el, path)
        ok = _inside(nodes.get(edge.source), tail) and _inside(nodes.get(edge.target), head)
        result.lines.append(
            f"edge image={image.id} mode={mode} id={edge.id} source={edge.source} target={edge.target} geometry={'ok' if ok else 'reversed-or-detached'}"
        )
        if not ok:
            result.findings.append(
                f"{where}{line}: edge {edge.id} geometry does not run from {edge.source} to {edge.target} (arrow head at {head})"
            )


def _ends(el: ET.Element, path: str) -> tuple[tuple[float, float], tuple[float, float]]:
    try:
        if el.tag == "line":
            return (float(el.attrib["x1"]), float(el.attrib["y1"])), (float(el.attrib["x2"]), float(el.attrib["y2"]))
        if el.tag == "path":
            nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", el.attrib["d"])]
            return (nums[0], nums[1]), (nums[-2], nums[-1])
    except (KeyError, ValueError, IndexError) as exc:
        raise CannotRun(f"{GATE}: {path} edge geometry is unreadable") from exc
    raise CannotRun(f"{GATE}: {path} edge element <{el.tag}> is not a line or path")


def _inside(node: ET.Element | None, point: tuple[float, float], slack: float = 2.0) -> bool:
    if node is None or node.tag != "rect":
        return False
    x, y, w, h = (float(node.attrib.get(k, 0)) for k in ("x", "y", "width", "height"))
    return x - slack <= point[0] <= x + w + slack and y - slack <= point[1] <= y + h + slack


def check_inventory(root: Path, contract: ThemeImageContract, result: Result) -> None:
    known = {p: i for i in contract.images for p in i.assets.values()}
    decl_text = require(GATE, root, DECLARATION).decode()
    for document in contract.documents:
        for line, src, alt in discover(root, document):
            if src in contract.exclude:
                result.lines.append(f"exclude doc={document} src={src} reason={contract.exclude[src]}")
                continue
            image = known.get(_resolve(document, src)) if not urlparse(src).scheme else None
            if image is None:
                result.findings.append(f"{document}:{line}: image {src} is not accounted for in {DECLARATION}")
                continue
            if not alt.strip() or alt != image.alt:
                result.findings.append(
                    f"{document}:{line}: image {src} alt {alt!r} is not the declared alt text {image.alt!r}"
                )
    for image in contract.images:
        for mode in MODES:
            result.lines.append(
                f"inventory image={image.id} mode={mode} asset={image.assets[mode]} digest={sha(read(root, image.assets[mode]) or b'absent')}"
            )
            check_asset(root, image, mode, result)
    result.lines.append(
        f"inventory images={len(contract.images)} declaration={contract.declaration_digest} lines={decl_text.count(chr(10)) + 1}"
    )


# --- rendered evidence ------------------------------------------------------------------------------


def site_digest(site: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(x for x in site.rglob("*") if x.is_file()):
        h.update(p.relative_to(site).as_posix().encode() + b"\0" + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()[:16]


def find_browsers() -> list[str]:
    found = [shutil.which(n) for n in ("google-chrome", "chromium", "chromium-browser")]
    for pattern in (
        "/opt/pw-browsers/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell",
        str(
            Path.home()
            / ".cache/ms-playwright/chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"
        ),
    ):
        found += sorted(glob.glob(pattern))[-1:]
    return [b for b in found if b]


def _serve(site: Path) -> Iterator[str]:
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

        def do_GET(self) -> None:  # noqa: N802
            if self.path.split("?")[0] == _HARNESS:
                body = _PROBE_JS.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                super().do_GET()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(site)))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def browser_environment() -> dict[str, str]:
    """The scrubbed environment a browser render runs under: the allowlist only.

    Every other ambient variable — a session bus address, a proxy, a locale
    hook — is dropped, so the render cannot hang on or observe the host.
    """
    ambient = process_environment()
    return {name: value for name, value in ambient.items() if name in BROWSER_ENV_ALLOWLIST}


def _browse(browser: str, url: str, mode: str, shot: Path) -> dict:
    flags = [
        "--headless=new",
        "--no-sandbox",
        "--disable-gpu",
        "--hide-scrollbars",
        "--window-size=1200,900",
        "--virtual-time-budget=6000",
    ]
    if mode == "dark":
        flags.append("--force-dark-mode")
    try:
        done = subprocess.run(
            [browser, *flags, f"--screenshot={shot}", "--dump-dom", url],
            capture_output=True,
            text=True,
            timeout=240,
            env=browser_environment(),
            check=True,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise CannotRun(f"{GATE}: the browser failed to render {url}: {exc}") from exc
    m = re.search(r'data-probe="([^"]*)"', done.stdout)
    if m is None:
        raise CannotRun(f"{GATE}: the page probe did not run for {url}")
    import html

    probe = json.loads(html.unescape(m[1]))
    probe["screenshot"] = sha(shot.read_bytes()) if shot.is_file() else "absent"
    return probe


def _expected(image: ThemeImage, path: str) -> bool:
    return any(path.endswith(s) for s in image.served.values())


def render(site: Path, contract: ThemeImageContract) -> list[dict]:
    """One record per image and media mode, from a real browser rendering the served artifact."""
    browsers = find_browsers()
    if not browsers:
        raise CannotRun(f"{GATE}: no browser is available to render the served artifact")
    records: list[dict] = []
    with tempfile.TemporaryDirectory() as tmp:
        for mode in MODES:
            probes: dict[str, dict] = {}
            for browser in browsers:
                probes = {}
                with _server(site) as base:
                    for page in sorted({i.page for i in contract.images}):
                        if not (site / page).is_file():
                            raise CannotRun(f"{GATE}: the served artifact has no page {page}")
                        probes[page] = _browse(
                            browser, f"{base}{_HARNESS}?page=/{page}", mode, Path(tmp) / f"{mode}-{sha(page)}.png"
                        )
                if all(p["dark"] == (mode == "dark") for p in probes.values()):
                    break
            else:
                raise CannotRun(f"{GATE}: no available browser honours the {mode} media setting")
            for image in contract.images:
                probe = probes[image.page]
                shown = next(
                    (i for i in probe["imgs"] if _expected(image, urlparse(i["currentSrc"] or i["src"]).path)), None
                )
                records.append(
                    {
                        "image": image.id,
                        "mode": mode,
                        "page": image.page,
                        "page_digest": sha((site / image.page).read_bytes()),
                        "found": shown is not None,
                        "current_src": urlparse(shown["currentSrc"]).path if shown else None,
                        "loaded": bool(shown and shown["loaded"]),
                        "width": shown["width"] if shown else 0,
                        "height": shown["height"] if shown else 0,
                        "alt": shown["alt"] if shown else None,
                        "screenshot": probe["screenshot"],
                    }
                )
    return records


import contextlib  # noqa: E402

_server = contextlib.contextmanager(_serve)


def evaluate(contract: ThemeImageContract, records: list[dict], result: Result) -> None:
    by = {(r["image"], r["mode"]): r for r in records}
    for image in contract.images:
        for mode in MODES:
            r = by.get((image.id, mode))
            if r is None:
                raise CannotRun(f"{GATE}: no render record for image {image.id} in {mode} mode")
            result.lines.append(
                f"render image={image.id} mode={mode} page={r['page']} currentSrc={r['current_src']} loaded={'yes' if r['loaded'] else 'no'} "
                f"geometry={r['width']}x{r['height']} alt={r['alt']!r} screenshot={r['screenshot']}"
            )
            where = f"{r['page']}:{image.id}[{mode}]"
            if not r["found"]:
                result.findings.append(f"{where}: image is not present in the served page")
                continue
            if not r["loaded"]:
                result.findings.append(f"{where}: {r['current_src']} did not load")
            if r["width"] <= 0 or r["height"] <= 0:
                result.findings.append(f"{where}: image has no visible geometry")
            if r["alt"] != image.alt:
                result.findings.append(f"{where}: served alt {r['alt']!r} is not {image.alt!r}")
            want = image.served[mode]
            if not str(r["current_src"]).endswith(want):
                result.findings.append(f"{where}: {mode} mode chose {r['current_src']}, expected {want}")


def receipt_bind(root: Path, contract: ThemeImageContract, site: Path) -> dict:
    assets = {p: sha(read(root, p) or b"absent") for i in contract.images for p in i.assets.values()}
    return {"declaration": contract.declaration_digest, "assets": assets, "site": site_digest(site)}


def check(
    root: Path, *, site: Path | None = None, receipt: Path | None = None, write_receipt: Path | None = None
) -> Result:
    contract = load_contract(root)
    result = Result()
    check_inventory(root, contract, result)
    if receipt is not None:
        if site is None:
            raise CannotRun(f"{GATE}: a receipt is bound to a served artifact; give --site")
        try:
            saved = json.loads(receipt.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CannotRun(f"{GATE}: the receipt is unreadable: {exc}") from exc
        if saved.get("bind") != receipt_bind(root, contract, site):
            raise CannotRun(f"{GATE}: the receipt is stale: its declaration, asset or artifact digests no longer match")
        evaluate(contract, saved["records"], result)
    elif site is not None:
        records = render(site, contract)
        evaluate(contract, records, result)
        if write_receipt is not None:
            write_receipt.write_text(
                json.dumps({"bind": receipt_bind(root, contract, site), "records": records}, indent=1), encoding="utf-8"
            )
    return result


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog=GATE, description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--site", type=Path, help="render this built site in a browser under both media settings")
    parser.add_argument("--receipt", type=Path, help="consume a render receipt instead of rendering")
    parser.add_argument("--write-receipt", type=Path, help="write the render receipt")
    args = parser.parse_args(argv)
    return finish(
        GATE,
        "image theme",
        check(repo_root(args.root), site=args.site, receipt=args.receipt, write_receipt=args.write_receipt),
    )


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
