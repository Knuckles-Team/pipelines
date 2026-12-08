"""The shared TypeScript lint preset contract reference test (PIPE-TS-LINT).

The contract text is the fleet standard; this test guards it. It reads the tracked
contract, checks every clause section with its required content, and proves the checker
fires on a truncated contract (the known-bad pair the contract's own proof rules demand).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

CONTRACT = Path(__file__).parents[1] / "reference" / "ts-lint-preset.md"

# Each clause section and the content it must carry. A section is present only with a
# non-empty body; a heading alone is a finding.
SECTIONS: dict[str, tuple[str, ...]] = {
    "Baseline": (
        r"strict type-checked",
        r"no-floating-promises",
        r"no-explicit-any",
        r"ban-ts-comment",
        r"no-unsafe-",
        r"test",
    ),
    "Accessibility": (
        r"jsx-a11y",
        r"error",
        r"ledger",
        r"owner",
        r"review-by",
        r"self-updating",
    ),
    "Boundaries": (
        r"no-restricted-imports",
        r"no-restricted-globals",
        r"no-restricted-syntax",
        r"group",
        r"message",
        r"owning layer",
    ),
    "HTML rendering safety": (
        r"react/no-danger",
        r"error",
        r"dangerouslySetInnerHTML",
        r"sanitiz",
    ),
    "Effect cleanup": (
        r"useEffect",
        r"cleanup",
        r"listener",
        r"subscription",
        r"timer",
        r"leak test",
    ),
    "Named exports": (
        r"named",
        r"default export",
        r"warn",
        r"ledger",
        r"measured",
    ),
    "Proof rules": (
        r"known-bad",
        r"universe",
        r"empty",
        r"behaviour",
    ),
}


def _section_body(text: str, heading: str) -> str | None:
    """Return the body of ``## <heading>`` up to the next heading, or None."""
    match = re.search(
        rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)",
        text,
        re.MULTILINE | re.DOTALL,
    )
    return match.group(1) if match else None


def check_contract(text: str) -> list[str]:
    """Every finding of the contract text: missing sections and missing clause content."""
    findings: list[str] = []
    for heading, required in SECTIONS.items():
        body = _section_body(text, heading)
        if body is None:
            findings.append(f"missing section: {heading}")
            continue
        if not body.strip():
            findings.append(f"empty section: {heading}")
            continue
        for pattern in required:
            if not re.search(pattern, body, re.IGNORECASE):
                findings.append(f"{heading}: section does not carry /{pattern}/")
    return findings


# spec: PIPE-TS-LINT-R001
@pytest.mark.spec("PIPE-TS-LINT-R001")
def test_baseline_section() -> None:
    findings = [f for f in check_contract(CONTRACT.read_text(encoding="utf-8")) if f.startswith("Baseline")]
    assert findings == []


# spec: PIPE-TS-LINT-R002
@pytest.mark.spec("PIPE-TS-LINT-R002")
def test_accessibility_section() -> None:
    findings = [f for f in check_contract(CONTRACT.read_text(encoding="utf-8")) if f.startswith("Accessibility")]
    assert findings == []


# spec: PIPE-TS-LINT-R003
@pytest.mark.spec("PIPE-TS-LINT-R003")
def test_boundaries_section() -> None:
    findings = [f for f in check_contract(CONTRACT.read_text(encoding="utf-8")) if f.startswith("Boundaries")]
    assert findings == []


# spec: PIPE-TS-LINT-R004
@pytest.mark.spec("PIPE-TS-LINT-R004")
def test_html_safety_section() -> None:
    findings = [
        f for f in check_contract(CONTRACT.read_text(encoding="utf-8")) if f.startswith("HTML rendering safety")
    ]
    assert findings == []


# spec: PIPE-TS-LINT-R005
@pytest.mark.spec("PIPE-TS-LINT-R005")
def test_cleanup_section() -> None:
    findings = [f for f in check_contract(CONTRACT.read_text(encoding="utf-8")) if f.startswith("Effect cleanup")]
    assert findings == []


# spec: PIPE-TS-LINT-R006
@pytest.mark.spec("PIPE-TS-LINT-R006")
def test_named_exports_section() -> None:
    findings = [f for f in check_contract(CONTRACT.read_text(encoding="utf-8")) if f.startswith("Named exports")]
    assert findings == []


# spec: PIPE-TS-LINT-R007
@pytest.mark.spec("PIPE-TS-LINT-R007")
def test_proof_section() -> None:
    findings = [f for f in check_contract(CONTRACT.read_text(encoding="utf-8")) if f.startswith("Proof rules")]
    assert findings == []


# spec: PIPE-TS-LINT-R007
@pytest.mark.spec("PIPE-TS-LINT-R007")
def test_truncated_contract_reports_findings() -> None:
    text = CONTRACT.read_text(encoding="utf-8")
    truncated = re.sub(r"(?s)## Named exports\n.*?(?=^## )", "", text, count=1, flags=re.MULTILINE)
    assert "## Named exports" not in truncated
    findings = check_contract(truncated)
    assert any("Named exports" in finding for finding in findings)


# spec: PIPE-TS-LINT-R007
@pytest.mark.spec("PIPE-TS-LINT-R007")
def test_empty_universe_of_sections_fails() -> None:
    findings = check_contract("# Empty contract\n\nNo clauses.\n")
    assert len(findings) == len(SECTIONS)
    assert all(finding.startswith("missing section") for finding in findings)
