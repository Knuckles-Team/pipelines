#!/usr/bin/env python3
"""Build a representative set of sites under one local origin, so links can be clicked across them.

    python scripts/preview_site.py --hub PATH_TO_FRONT_SITE_REPO \\
        --site scion-sdk=PATH --site keycloak-agent=PATH --canopy BUILT_CANOPY_DIR \\
        --use-cases USE_CASE_SITE_DIR --serve

The front site (hub, connector directory, registry) goes at the root; each ``--site`` repository
is built with the shared theme exactly as the Pages workflow builds it and placed in a folder of
its own; Canopy and the use cases are copied in. Only tracked files of each repository are used,
so no checkout is touched. ``--check`` runs the link checker over the result. Needs ``mkdocs``
with the material theme and network access once, for the verified design tokens.
See PIPE-PAGES-R094.
"""

from __future__ import annotations

import argparse
import functools
import json
import http.server
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

PIPELINES = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PIPELINES))
from scripts import site_links, sync_mkdocs_theme  # noqa: E402

CONTENT_DIRS = ("docs", "pages", ".config", "specs")


def tracked_copy(repo: Path, dest: Path) -> None:
    """The repository's tracked content and config, without touching the checkout."""
    dest.mkdir(parents=True)
    archive = subprocess.run(
        ["git", "-C", str(repo), "archive", "HEAD", "mkdocs.yml", *CONTENT_DIRS], capture_output=True
    )
    if archive.returncode != 0:
        archive = subprocess.run(["git", "-C", str(repo), "archive", "HEAD"], capture_output=True, check=True)
    subprocess.run(["tar", "x", "-C", str(dest)], input=archive.stdout, check=True)


def build_site(slug: str, repo: Path, out: Path, tokens_css: str, origin: str, work: Path) -> None:
    """Build one documentation site the way pages_pipeline.yml does, into ``out/<slug>``."""
    tree = work / slug
    tracked_copy(repo, tree)
    content = "pages" if (tree / "pages").is_dir() and not (tree / "docs").is_dir() else "docs"
    (tree / ".pipeline-theme").symlink_to(PIPELINES, target_is_directory=True)
    sync_mkdocs_theme.sync_theme(source_root=PIPELINES, repository_root=tree, content_source=content, mode="sync")
    shell = tree / content / "assets" / "shell"
    shell.mkdir(parents=True, exist_ok=True)
    (shell / "tokens.css").write_text(tokens_css, encoding="utf-8")
    manifest = tree / "mkdocs.yml"
    text = manifest.read_text(encoding="utf-8") if manifest.is_file() else f"site_name: {slug}\ndocs_dir: {content}\n"
    if not text.startswith("INHERIT:") and "\nINHERIT:" not in text:
        text = "INHERIT: .pipeline-theme/templates/mkdocs-theme/base.mkdocs.yml\n" + text
    manifest.write_text(text, encoding="utf-8")
    env = dict(os.environ, SPEC_DELIVERY_ENABLED="false", ARCHITECTURE_EXPLORER_ENABLED="true")
    subprocess.run(["mkdocs", "build", "-q", "-d", str(out / slug)], cwd=tree, env=env, check=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hub", type=Path, required=True, help="the front-site repository checkout")
    parser.add_argument(
        "--site", action="append", default=[], metavar="SLUG=PATH", help="a documentation site repository"
    )
    parser.add_argument("--canopy", type=Path, help="a built Canopy directory, published at /architecture/")
    parser.add_argument("--skills-src", type=Path, help="one checkout per project, read for the skills reference")
    parser.add_argument("--use-cases", type=Path, help="the use-case site directory, published at /use-cases/")
    parser.add_argument("--out", type=Path, default=Path(tempfile.gettempdir()) / "site-preview")
    parser.add_argument("--port", type=int, default=8800)
    parser.add_argument("--serve", action="store_true")
    parser.add_argument("--check", action="store_true", help="run the link checker over the result")
    args = parser.parse_args(argv)
    origin = f"http://localhost:{args.port}"

    spec = importlib.util.spec_from_file_location("build_site", args.hub / "scripts/build_site.py")
    hub = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(args.hub / "scripts"))
    spec.loader.exec_module(hub)
    hub.build(
        PIPELINES,
        args.out,
        base=origin,
        offline=False,
        status=None,
        usecases=args.use_cases,
        videos=None,
        skills_src=args.skills_src,
    )
    tokens = hub._tokens(PIPELINES)
    with tempfile.TemporaryDirectory() as work:
        for item in args.site:
            slug, _, path = item.partition("=")
            print(f"building {slug} ...", flush=True)
            build_site(slug, Path(path), args.out, tokens, origin, Path(work))
    if args.canopy:
        shutil.copytree(args.canopy, args.out / "architecture", dirs_exist_ok=True)
    print(f"preview tree: {args.out}")
    status = 0
    if args.check:
        registry = json.loads((args.out / "ecosystem.json").read_text(encoding="utf-8"))
        known = {e["id"] for kind in ("projects", "connectors") for e in registry.get(kind, [])}
        unbuilt = frozenset(slug for slug in known if not (args.out / slug).is_dir())
        problems, _ = site_links.check_tree(args.out, origin=origin, unbuilt=unbuilt)
        for line in problems:
            print(line, file=sys.stderr)
        print(f"link check: {len(problems)} problems")
        status = 1 if problems else 0
    if args.serve:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(args.out))
        handler.log_message = lambda *a, **k: None  # type: ignore[method-assign]
        server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
        print(f"serving {origin}/  (Ctrl-C to stop)")
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass
    return status


if __name__ == "__main__":
    raise SystemExit(main())
