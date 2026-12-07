"""The MCP first-try eval run is an explicit state machine with typed refusals (PIPE-GATES-R107.4)."""

from __future__ import annotations

import pytest

from pipelines_hooks.mcp_first_try import machine

#: The specified legal edges, exactly (PIPE-GATES-R107.4).
LEGAL = {
    ("queued", "start"): "running",
    ("queued", "refuse"): "failed",
    ("running", "score"): "scored",
    ("running", "refuse"): "failed",
    ("scored", "pass"): "passed",
    ("scored", "refuse"): "failed",
}


# spec: PIPE-GATES-R107.4
def test_every_legal_edge_and_each_illegal_edge_is_refused() -> None:
    assert machine.TABLE == LEGAL
    assert machine.INITIAL == "queued"
    assert machine.TERMINAL == ("passed", "failed")
    assert machine.STATES == ("queued", "running", "scored", "passed", "failed")
    for state in machine.STATES:
        for event in machine.EVENTS:
            if (state, event) in machine.TABLE:
                assert machine.transition(state, event) == machine.TABLE[(state, event)]
            else:
                with pytest.raises(machine.IllegalTransition) as raised:
                    machine.transition(state, event)
                assert raised.value.code == "ILLEGAL_TRANSITION"
                assert raised.value.state == state and raised.value.event == event
    # The harness owns the first three states; the gate owns the last two, and they are terminal.
    for state in machine.TERMINAL:
        assert all((state, event) not in machine.TABLE for event in machine.EVENTS)
