"""Overlap check: a connector spec records the connectors considered and why none fits.

The fleet rule is fewest connectors: overlapping sources share one connector. Before a
connector spec is delivered, its ``## Overlap check`` section names the connectors considered
and why none fits (the fleet rule of PIPE-CONNSPEC-R195 and PIPE-CONNSPEC-R197). The check here
reports each connector spec directory whose ``spec.md`` holds no such section (PIPE-CONNSPEC-R199).
The connector detection (``is_connector_repo``), the touched-spec rule (``narrative.is_touched``)
and the advisory tag (``ADVISORY_TAG``) are reused from the cross-connector use cases check and
the spec-standard wiring: this module adds no second parser and no second connector detector.
"""

from __future__ import annotations

import re
from pathlib import Path

#: The section heading every connector spec must hold.
SECTION = "## Overlap check"

_HEADING_RE = re.compile(r"^## ", re.M)


def _section(text: str) -> str:
    """The text of the ``## Overlap check`` section, empty when absent or empty."""
    start = text.find(SECTION)
    if start < 0:
        return ""
    rest = text[start + len(SECTION) :]
    head = _HEADING_RE.search(rest)
    return rest[: head.start()] if head else rest


def check_overlap(spec_dir: Path) -> list[str]:
    """The findings of one connector spec directory's overlap check section."""
    try:
        text = (spec_dir / "spec.md").read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        text = ""
    if _section(text):
        return []
    return [f"spec.md holds no '{SECTION}' section"]
