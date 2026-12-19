"""MkDocs hook: expose the shared site shell markup to the theme templates.

Every ecosystem site, core or connector, runs this hook through the inherited base
configuration, so the header and footer are rendered by ``scripts/site_shell.py`` once.
The templates replace the ``__ASSETS__`` token with the page-relative shell asset path.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

_RENDERER = Path(__file__).resolve().parents[3] / "scripts" / "site_shell.py"
ASSET_BASE = "__ASSETS__/"


def _renderer():
    spec = importlib.util.spec_from_file_location("site_shell", _RENDERER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _on(value) -> bool:
    """An environment switch arrives as text: 'false', '0' and '' are off."""
    if isinstance(value, str):
        return value.strip().lower() not in {"", "0", "false", "no", "off"}
    return bool(value)


def on_config(config):
    shell_lib = _renderer()
    shell = shell_lib.load_shell()
    extra = config.setdefault("extra", {})
    current = (extra.get("ecosystem") or {}).get("current") or None
    project = shell_lib.find_project(shell, current) if current else None
    name = config.get("site_name") or ""
    site_url = config.get("site_url") or "#"
    links = []
    if _on(extra.get("spec_delivery")):
        links.append(("Delivery of this project", f"{site_url.rstrip('/')}/spec-delivery/"))
    node = (extra.get("architecture_nodes") or {}).get(current or "")
    if _on(extra.get("architecture_explorer")) and node:
        links.append(("This project in Canopy", f"/architecture/#node={node}"))
    record_path = extra.get("connector_record")
    if record_path:
        record = json.loads(Path(record_path).read_text(encoding="utf-8"))
        extra["cx"] = {
            "bar": shell_lib.connector_bar_html(record),
            "major": int(extra.get("hub_major", 1)),
            "title": f"{record['name']} | {record['category']['title']} | {shell['origin_name']}",
        }
    extra["sx"] = {
        "brand": shell_lib.brand_html(shell, ASSET_BASE),
        "project": shell_lib.project_html(shell, current if project else None, ASSET_BASE, name=name, href=site_url),
        "nav": shell_lib.nav_html(shell, current, ASSET_BASE),
        "drawer": shell_lib.drawer_links(shell, ASSET_BASE),
        "footer": shell_lib.footer_html(shell, repo=config.get("repo_url"), extra_links=links),
        "breakpoint": shell_lib.BREAKPOINT_EM,
    }
    return config
