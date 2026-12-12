"""The proof registry: one record per model check, and one staleness function.

The registry (``formal/proof-registry.json``) records, per proof unit, the
content hash of the model and its bound code, the toolchain digest the verdict
was produced under, and the verdict. Staleness is one pure function of the
recorded hash and the current hash (:data:`is_current`): the touched-proof gate
computes its touch set with it, and the status computation reports a formal row
VERIFIED only while its record is current. There is no second proof list.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from pipelines_hooks.formal.proofs import ProofUnit

#: The registry file, repo-relative.
REGISTRY_FILE = "formal/proof-registry.json"

#: The registry schema version.
SCHEMA_VERSION = 1

#: The one verdict the gate records.
VERDICT_CLEAN = "clean"


def file_digest(root: Path, relative: str) -> str:
    """The sha256 of one file's bytes, or ``missing`` when the file is absent."""
    path = root / relative
    if not path.is_file():
        return "missing"
    return hashlib.sha256(path.read_bytes()).hexdigest()


def content_hash(root: Path, unit: ProofUnit) -> str:
    """The content hash of a proof unit: its model file and its bound code.

    One digest over the sorted ``path:file-digest`` inventory, so the hash is a
    function of the unit's content alone. An absent file hashes as ``missing``
    and therefore never matches a recorded verdict.
    """
    files = (unit.model, *unit.bound_code)
    inventory = "\n".join(f"{path}:{file_digest(root, path)}" for path in sorted(files))
    return hashlib.sha256(inventory.encode("utf-8")).hexdigest()


def load_registry(root: Path) -> dict:
    """The committed registry document, or an empty one when absent."""
    path = root / REGISTRY_FILE
    if not path.is_file():
        return {"schema": SCHEMA_VERSION, "proofs": {}}
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict) or not isinstance(loaded.get("proofs"), dict):
        raise ValueError(f"{REGISTRY_FILE}: not a registry document")
    return loaded


def save_registry(root: Path, registry: dict) -> None:
    """Write the registry document (the gate's record; committed data)."""
    path = root / REGISTRY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def is_current(record: object, current: str, toolchain_digest: str) -> bool:
    """One staleness function: a record is current iff its verdict was clean and
    both its recorded content hash and its toolchain digest are current."""
    if not isinstance(record, dict):
        return False
    return (
        record.get("verdict") == VERDICT_CLEAN
        and record.get("content_hash") == current
        and record.get("toolchain_digest") == toolchain_digest
    )


def record_for(registry: dict, theorem: str) -> dict | None:
    """The record whose theorem is ``theorem``, or None."""
    for record in registry.get("proofs", {}).values():
        if isinstance(record, dict) and record.get("theorem") == theorem:
            return record
    return None


def theorem_index(registry: dict) -> dict[str, dict]:
    """The registry as theorem -> record."""
    index: dict[str, dict] = {}
    for record in registry.get("proofs", {}).values():
        if isinstance(record, dict) and isinstance(record.get("theorem"), str):
            index[record["theorem"]] = record
    return index


def proof_current(root: Path, registry: dict, unit: ProofUnit, toolchain_digest: str) -> bool:
    """Whether ``unit``'s check is recorded against the current content.

    A missing record is never current: a formal row without a recorded check
    never reports VERIFIED (PIPE-CONNSPEC-R191.2).
    """
    record = record_for(registry, unit.theorem)
    if record is None:
        return False
    return is_current(record, content_hash(root, unit), toolchain_digest)
