"""PIPE-CONNSPEC-R005: each core repository's development skill carries the Delivery contract section.

The fixture is the exact skill text of each core repository on its ``origin/main``, read read-only with the commit
that last touched the file. The test replays the requirement predicate over those bytes: no network call and no
consumer checkout. The timed ``Rapid delivery`` section it replaces contradicted the rule that delivery has no
time limit, so its absence is part of the proof.
"""

from __future__ import annotations

import json
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures/core_development_skills/main_skills.json"
CORE_REPOSITORIES = {"arbora", "axil", "medulla", "meristem", "overstory", "scion-sdk"}
CONTRACT_TERMS = (
    "fully implemented",
    "wired to its production entry point",
    "every test level",
    "bound to the row",
    "gates verify it",
    "no time limit",
)


# spec: PIPE-CONNSPEC-R005
def test_core_development_skills_carry_rapid_delivery_section() -> None:
    evidence = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert set(evidence) == CORE_REPOSITORIES
    for repo, row in evidence.items():
        assert row["path"].endswith(f"{repo}-development/SKILL.md"), repo
        assert row["headings"].count("## Delivery contract") == 1, repo
        assert not [h for h in row["headings"] if "minute" in h.lower() or h.startswith("## Rapid delivery")], repo
        section = row["delivery_contract"]
        assert section, repo
        for term in CONTRACT_TERMS:
            assert term in section, f"{repo}: the contract does not state {term!r}"
        for timer in ("self-timer", "300 s", "5 minutes", "minutes of active work", "agent count"):
            assert timer not in section, f"{repo}: {timer!r} contradicts the no-timers rule"
