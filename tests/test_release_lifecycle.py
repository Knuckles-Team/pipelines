"""The release lifecycle machine (PIPE-RELEASE-R029.7): one transition function, guarded events, typed refusals."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from rdflib import RDFS, Graph, Namespace

from pipelines_hooks.release import lifecycle

pytestmark = pytest.mark.spec("PIPE-RELEASE-R029.7")

COMMIT = "a" * 40
RL = Namespace("https://knuckles-team.github.io/ontology/release-lifecycle#")
KG = Namespace("https://knuckles-team.github.io/ontology/core#")


def _evidence(files: dict[str, bytes] | None = None, **overrides) -> dict:
    files = files if files is not None else {"x-1.0.0-py3-none-any.whl": b"x"}
    document = {
        "schema": 1,
        "passed": True,
        "manifest": [
            {
                "name": n.split("-")[0],
                "version": "1.0.0",
                "sha256": hashlib.sha256(d).hexdigest(),
                "commit": COMMIT,
                "platform": "any",
                "leg": "cluster",
            }
            for n, d in files.items()
        ],
        "image": {"digest": "sha256:" + "1" * 64},
        "checks": [{"name": "restart", "passed": True}],
    }
    return {**document, **overrides}


def _at(state: str) -> dict:
    return {"schema": 1, "state": state, "commit": COMMIT, "history": []}


@pytest.fixture
def files(tmp_path: Path) -> list[Path]:
    path = tmp_path / "x-1.0.0-py3-none-any.whl"
    path.write_bytes(b"x")
    return [path]


# one test per edge of the table


def test_candidate_smoke_pass_gives_smoked():
    assert lifecycle.advance(_at("candidate"), "smoke_pass", evidence=_evidence())["state"] == "smoked"


def test_smoked_write_evidence_gives_evidenced():
    assert lifecycle.advance(_at("smoked"), "write_evidence", evidence=_evidence())["state"] == "evidenced"


def test_evidenced_sign_off_gives_signed_off_and_records_who():
    after = lifecycle.advance(_at("evidenced"), "sign_off", evidence=_evidence(), by="the owner")
    assert after["state"] == "signed_off" and after["history"][-1]["by"] == "the owner"


def test_signed_off_publish_gives_published(files):
    assert lifecycle.advance(_at("signed_off"), "publish", evidence=_evidence(), files=files)["state"] == "published"


@pytest.mark.parametrize("state", ["candidate", "smoked", "evidenced", "signed_off"])
def test_every_unfinished_state_can_be_refused_with_a_reason(state):
    after = lifecycle.advance(_at(state), "refuse", reason="the smoke found a crash")
    assert after["state"] == "refused" and after["history"][-1]["reason"] == "the smoke found a crash"


def test_published_withdraw_gives_withdrawn():
    assert lifecycle.advance(_at("published"), "withdraw", reason="a bad wheel")["state"] == "withdrawn"


# every cell that is not an edge refuses, and the refusal is typed


@pytest.mark.parametrize("state", lifecycle.STATES)
@pytest.mark.parametrize("event", lifecycle.EVENTS)
def test_a_missing_cell_is_a_typed_refusal_and_a_present_one_is_in_the_table(state, event):
    if (state, event) in lifecycle.TABLE:
        assert lifecycle.transition(state, event) == lifecycle.TABLE[(state, event)]
    else:
        with pytest.raises(lifecycle.Refusal) as raised:
            lifecycle.transition(state, event)
        assert raised.value.code == "ILLEGAL_TRANSITION"


def test_the_terminal_states_have_no_outgoing_edge():
    assert not [edge for edge in lifecycle.TABLE if edge[0] in lifecycle.TERMINAL]


def test_every_state_is_reachable_from_the_start():
    seen, pending = set(), [lifecycle.INITIAL]
    while pending:
        state = pending.pop()
        if state not in seen:
            seen.add(state)
            pending += [target for (source, _), target in lifecycle.TABLE.items() if source == state]
    assert seen == set(lifecycle.STATES)


# the guards


def test_a_smoke_with_a_failed_or_no_check_does_not_advance():
    for evidence in (_evidence(checks=[]), _evidence(checks=[{"name": "k", "passed": False}]), None):
        with pytest.raises(lifecycle.Refusal) as raised:
            lifecycle.advance(_at("candidate"), "smoke_pass", evidence=evidence)
        assert raised.value.code == "SMOKE_NOT_PASSED"


def test_evidence_with_a_missing_required_platform_never_reaches_evidenced_or_published(files):
    evidence = _evidence(matrix={"x": ["win_amd64"]})
    for state, event in (("smoked", "write_evidence"), ("evidenced", "sign_off"), ("signed_off", "publish")):
        with pytest.raises(lifecycle.Refusal) as raised:
            lifecycle.advance(_at(state), event, evidence=evidence, files=files, by="o")
        assert raised.value.code == "PLATFORM_MISSING"


def test_evidence_with_a_failed_leg_is_refused():
    evidence = _evidence(legs=[{"name": "w", "passed": False}])
    with pytest.raises(lifecycle.Refusal) as raised:
        lifecycle.advance(_at("smoked"), "write_evidence", evidence=evidence)
    assert raised.value.code == "LEG_FAILED"


def test_unusable_evidence_is_refused():
    with pytest.raises(lifecycle.Refusal) as raised:
        lifecycle.advance(_at("smoked"), "write_evidence", evidence={"schema": 9})
    assert raised.value.code == "EVIDENCE_UNUSABLE"


def test_a_sign_off_names_who_approved():
    with pytest.raises(lifecycle.Refusal) as raised:
        lifecycle.advance(_at("evidenced"), "sign_off", evidence=_evidence(), by=" ")
    assert raised.value.code == "SIGN_OFF_MISSING"


def test_only_bytes_in_the_passing_evidence_are_published(files, tmp_path):
    other = tmp_path / "y-1.0.0-py3-none-any.whl"
    other.write_bytes(b"not tested")
    for changed in ([*files, other], [other]):
        with pytest.raises(lifecycle.Refusal) as raised:
            lifecycle.advance(_at("signed_off"), "publish", evidence=_evidence(), files=changed)
        assert raised.value.code == "NOT_TESTED_BYTES"
    with pytest.raises(lifecycle.Refusal) as raised:
        lifecycle.advance(_at("signed_off"), "publish", evidence=_evidence(), files=[])
    assert raised.value.code == "NOT_TESTED_BYTES"


@pytest.mark.parametrize("event", ["refuse", "withdraw"])
def test_a_refusal_or_withdrawal_records_why(event):
    state = "published" if event == "withdraw" else "candidate"
    with pytest.raises(lifecycle.Refusal) as raised:
        lifecycle.advance(_at(state), event)
    assert raised.value.code == "REASON_MISSING"


def test_a_refused_event_leaves_the_record_as_it_was(files):
    record = _at("signed_off")
    with pytest.raises(lifecycle.Refusal):
        lifecycle.advance(record, "publish", evidence=_evidence(), files=[])
    assert record == _at("signed_off")


# the state is data


def test_the_state_comes_from_the_record_not_from_which_files_exist(tmp_path, files):
    path = tmp_path / "release-state.json"
    lifecycle.save(path, _at("evidenced"))
    assert lifecycle.load(path)["state"] == "evidenced"
    with pytest.raises(
        lifecycle.Refusal
    ) as raised:  # the bytes and the evidence are all there, the record says not yet
        lifecycle.advance(lifecycle.load(path), "publish", evidence=_evidence(), files=files)
    assert raised.value.code == "ILLEGAL_TRANSITION"


@pytest.mark.parametrize(
    "content", ["not json", "{}", json.dumps({"schema": 1, "state": "bogus", "commit": "c", "history": []})]
)
def test_an_unusable_record_is_refused(tmp_path, content):
    path = tmp_path / "r.json"
    path.write_text(content)
    with pytest.raises(lifecycle.Refusal) as raised:
        lifecycle.load(path)
    assert raised.value.code == "RECORD_UNUSABLE"


def test_the_cli_runs_the_whole_path_and_persists_each_step(tmp_path, files):
    record, evidence = tmp_path / "release-state.json", tmp_path / "evidence.json"
    evidence.write_text(json.dumps(_evidence()))
    steps = [("smoke_pass", []), ("write_evidence", []), ("sign_off", ["--by", "owner"]), ("publish", [str(files[0])])]
    assert lifecycle.main(["init", "--record", str(record), "--commit", COMMIT]) == 0
    for event, extra in steps:
        assert (
            lifecycle.main(["advance", "--record", str(record), "--event", event, "--evidence", str(evidence), *extra])
            == 0
        )
    assert json.loads(record.read_text())["state"] == "published"
    assert [h["event"] for h in json.loads(record.read_text())["history"]] == [e for e, _ in steps]
    assert lifecycle.main(["advance", "--record", str(record), "--event", "withdraw", "--reason", "bad"]) == 0
    assert lifecycle.main(["advance", "--record", str(record), "--event", "publish", "--evidence", str(evidence)]) == 1


# the ontology describes the same machine


def test_the_ontology_names_the_same_states_events_and_edges():
    graph = Graph().parse(Path(lifecycle.__file__).parent / "ontology" / "release_lifecycle.ttl")

    def camel(word: str) -> str:
        return "".join(part.capitalize() for part in word.split("_"))

    states = {s for s in graph.subjects(RDFS.subClassOf, KG.State)}
    assert states == {RL[camel(s)] for s in lifecycle.STATES}
    events = {e for e in graph.subjects(RDFS.subClassOf, KG.Event)}
    assert events == {RL[camel(e) + "Event"] for e in lifecycle.EVENTS}
    assert {t for t in graph.subjects(RDFS.subClassOf, KG.TerminalState)} == {RL[camel(s)] for s in lifecycle.TERMINAL}
    edges = {
        (next(graph.objects(e, KG.fromState)), next(graph.objects(e, KG.firedBy)), next(graph.objects(e, KG.toState)))
        for e in graph.subjects(RDFS.subClassOf, KG.Transition)
    }
    assert edges == {(RL[camel(s)], RL[camel(e) + "Event"], RL[camel(t)]) for (s, e), t in lifecycle.TABLE.items()}
    assert (RL.Release, RDFS.subClassOf, KG.StateMachine) in graph
    assert (RL.ReleaseTransitionRefused, RDFS.subClassOf, KG.TransitionRefused) in graph
    assert all(code in str(next(graph.objects(RL.ReleaseTransitionRefused, RDFS.comment))) for code in lifecycle.CODES)
