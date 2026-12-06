"""The crypto-agility standard is one reference document (PIPE-GATES-R112): approved
posture, CBOM-style inventory, quarterly cadence, advisory form."""

from __future__ import annotations

from pathlib import Path

import pytest
import tomllib

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "reference" / "crypto-agility.md"

#: The eight blocking gates of PIPE-GATES-R001. The inventory expectation is advisory and joins none.
BLOCKING_GATES = {"format", "hygiene", "secrets", "types", "tests-fast", "spec", "tests", "supply-chain"}


def _doc() -> str:
    return DOC.read_text(encoding="utf-8")


# spec: PIPE-GATES-R112.1
@pytest.mark.spec("PIPE-GATES-R112.1")
def test_the_standard_names_the_posture_the_inventory_and_the_cadence() -> None:
    text = _doc()
    # Transport and key establishment: TLS 1.3 preferred, hybrid where peers support it.
    assert "TLS 1.3" in text and "preferred" in text
    assert "RFC 9846" in text
    assert "hybrid key exchange" in text and "RFC 10024" in text and "X25519MLKEM768" in text
    # Migration path to the standardized post-quantum algorithms.
    for term in ("ML-KEM", "ML-DSA", "SLH-DSA", "FIPS 203", "FIPS 204", "FIPS 205"):
        assert term in text, f"the standard does not name {term}"
    # Legacy algorithms to phase out, with the approved stopgap sizes where migration is pending.
    assert "phase out" in text.lower()
    assert "stopgap" in text
    assert "RSA-2048" in text and "P-256" in text and "SHA-256" in text
    assert "SHA-1" in text and "MD5" in text


# spec: PIPE-GATES-R112.2
@pytest.mark.spec("PIPE-GATES-R112.2")
def test_the_inventory_covers_four_categories_and_stays_advisory() -> None:
    text = _doc()
    # The CBOM-style inventory records the four categories.
    assert "CBOM" in text
    for category in ("key establishment", "signatures", "certificates", "credentials"):
        assert category in text.lower(), f"the inventory does not cover {category}"
    # Selection is centralized and swappable without touching consumers.
    assert "centralized" in text and "swappable" in text
    assert "never hardcode" in text
    # Quarterly re-inventory, in advisory form: no gate set and no blocking.
    assert "quarter" in text.lower()
    assert "advisory" in text and "enters no gate set" in text
    assert "never block" in text


# spec: PIPE-GATES-R112
# spec: PIPE-GATES-R112.3
@pytest.mark.spec("PIPE-GATES-R112")
@pytest.mark.spec("PIPE-GATES-R112.3")
def test_the_readme_links_the_standard() -> None:
    assert "reference/crypto-agility.md" in (ROOT / "README.md").read_text(encoding="utf-8")
    gate_sets = tomllib.loads((ROOT / "pipelines_hooks" / "gate_sets.toml").read_text(encoding="utf-8"))
    assert set(gate_sets["blocking"]) == BLOCKING_GATES
    for key in ("blocking", "fast", "full"):
        assert not any("crypto" in gate or "inventory" in gate for gate in gate_sets[key])
