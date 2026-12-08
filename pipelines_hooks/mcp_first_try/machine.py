"""The MCP first-try eval run is an explicit state machine (PIPE-GATES-R107.4).

States: ``queued``, ``running``, ``scored``, ``passed``, ``failed``. The harness
owns the first three states (ARBORA-FLEET-R094.5); the gate owns the last two.
Legal edges: ``queued`` to ``running``, ``running`` to ``scored``, ``scored`` to
``passed`` when the verdict holds, ``scored`` to ``failed`` when it refuses, and
``queued`` or ``running`` to ``failed`` on a typed refusal. ``passed`` and
``failed`` are terminal.

The table is the sparse matrix the state-machine rows use: rows are states,
columns are events, a cell holds the target state or nothing, and a missing
cell is a typed :class:`IllegalTransition` refusal.
"""

from __future__ import annotations

#: The state a run starts in.
INITIAL = "queued"
#: The terminal states: no event leaves them.
TERMINAL = ("passed", "failed")
STATES = ("queued", "running", "scored", *TERMINAL)
EVENTS = ("start", "score", "pass", "refuse")

#: The sparse transition matrix ``(state, event) -> next state``; a missing cell refuses.
TABLE: dict[tuple[str, str], str] = {
    ("queued", "start"): "running",
    ("queued", "refuse"): "failed",
    ("running", "score"): "scored",
    ("running", "refuse"): "failed",
    ("scored", "pass"): "passed",
    ("scored", "refuse"): "failed",
}

#: The refusal code of a missing cell.
CODE = "ILLEGAL_TRANSITION"


class IllegalTransition(Exception):
    """A typed refusal: the event has no legal edge from the state."""

    def __init__(self, state: str, event: str) -> None:
        super().__init__(f"{CODE}: no edge from {state} on {event}")
        self.code = CODE
        self.state = state
        self.event = event


def transition(state: str, event: str) -> str:
    """The next state of one edge; :class:`IllegalTransition` on any missing cell."""
    try:
        return TABLE[(state, event)]
    except KeyError:
        raise IllegalTransition(state, event) from None
