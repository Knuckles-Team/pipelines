"""The records of check result reuse: a declaration, a key and a stored result (PIPE-GATES-R110.1)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

#: The version of the key and the stored record; a change invalidates every stored result.
SCHEMA = 1
DEFAULT_MAX_AGE_DAYS = 14
MAX_AGE_BOUNDS = (1, 90)


@dataclass(frozen=True)
class CheckDeclaration:
    """The inputs that decide one check's result, as declared by the repository."""

    id: str
    files: tuple[str, ...] = ()
    config: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()
    commands: tuple[str, ...] = ()
    env: tuple[str, ...] = ()
    volatile: bool = False
    max_age_days: int = DEFAULT_MAX_AGE_DAYS


@dataclass(frozen=True)
class CheckKey:
    """The digest of one check's declared inputs; ``short`` is the 12 hex characters shown in logs."""

    check: str
    digest: str

    @property
    def hex(self) -> str:
        return self.digest.removeprefix("sha256:")

    @property
    def short(self) -> str:
        return self.hex[:12]


@dataclass(frozen=True)
class CheckResult:
    """One stored verdict: the check passed on the inputs of ``key``."""

    check: str
    key: str
    outcome: str
    producer: str
    duration_s: float
    created_at: str
    schema: int = SCHEMA

    def to_json(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_json(cls, raw: object) -> CheckResult | None:
        """The record a document holds, or ``None`` when it is not a well formed record."""
        if not isinstance(raw, dict):
            return None
        try:
            return cls(
                check=str(raw["check"]),
                key=str(raw["key"]),
                outcome=str(raw["outcome"]),
                producer=str(raw["producer"]),
                duration_s=float(raw["duration_s"]),
                created_at=str(raw["created_at"]),
                schema=int(raw["schema"]),
            )
        except (KeyError, TypeError, ValueError):
            return None
