"""The release candidate machine (PIPE-RELEASE-R035): one transition function, guarded events, typed refusals."""

from __future__ import annotations

import copy
import hashlib
import itertools
import json
import re
from pathlib import Path

import pytest
from rdflib import RDFS, Graph, Namespace

from pipelines_hooks.release import candidate_machine as machine

pytestmark = pytest.mark.spec("PIPE-RELEASE-R035.1")

COMMIT = "a" * 40
PLATFORMS = ["manylinux_2_28_x86_64", "win_amd64", "sdist"]
FILES = {
    "medulla-3.3.6-cp39-abi3-manylinux_2_28_x86_64.whl": ("manylinux_2_28_x86_64", b"linux"),
    "medulla-3.3.6-cp39-abi3-win_amd64.whl": ("win_amd64", b"windows"),
    "medulla-3.3.6.tar.gz": ("sdist", b"source"),
}
RL = Namespace("https://knuckles-team.github.io/ontology/release-candidate#")
KG = Namespace("https://knuckles-team.github.io/ontology/core#")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _manifest() -> list[dict]:
    return [
        {"name": "medulla", "version": "3.3.6", "sha256": _sha(data), "commit": COMMIT, "platform": platform}
        for platform, data in FILES.values()
    ]


def _evidence() -> dict:
    manifest = _manifest()
    return {
        "schema": 2,
        "passed": True,
        "manifest": manifest,
        "image": {"digest": "sha256:" + "1" * 64},
        "checks": [{"name": "restart", "passed": True}],
        "required_platforms": PLATFORMS,
        "legs": [{"platform": r["platform"], "sha256": r["sha256"], "passed": True, "run": "run-1"} for r in manifest],
    }


def _preflight(**row) -> dict:
    """A passing candidate preflight report of the fixture manifest; ``row`` overrides one flag on every row."""
    rows = [
        {**r, "file": "f", "clean": True, "bytecode": [], "rebuilt": True, "source": True, "in_lock": True, **row}
        for r in _manifest()
    ]
    return {"schema": 1, "rows": rows, "lock_checked": True, "lock_extra": []}


def _record(state: str = "BUILT", **extra) -> dict:
    record = machine.seal("c1", COMMIT, _manifest(), PLATFORMS)
    return {**record, "state": state, **extra}


def _evidenced() -> dict:
    return machine.transition(_record("SMOKING"), "record_evidence_pass", evidence=_evidence())


def _signed() -> dict:
    return machine.transition(_evidenced(), "sign_off", evidence=_evidence(), signer="the owner")


@pytest.fixture
def files(tmp_path: Path) -> list[Path]:
    out = []
    for name, (_, data) in FILES.items():
        (tmp_path / name).write_bytes(data)
        out.append(tmp_path / name)
    return out


def _refused(code: str, *args, **kwargs):
    with pytest.raises(machine.Refusal) as raised:
        machine.transition(*args, **kwargs)
    assert raised.value.code == code
    return raised.value


# one test per edge


def test_a_sealed_candidate_starts_its_smoke():
    assert machine.transition(_record(), "start_smoke", evidence=_preflight())["state"] == "SMOKING"


def test_passing_evidence_with_every_required_leg_is_recorded():
    after = machine.transition(_record("SMOKING"), "record_evidence_pass", evidence=_evidence())
    assert after["state"] == "EVIDENCED" and after["evidence_digest"] == machine.evidence_digest(_evidence())


def test_failing_or_incomplete_evidence_fails_the_candidate():
    assert machine.transition(_record("SMOKING"), "record_evidence_fail", reason="a check failed")["state"] == "FAILED"
    bad = _evidence()
    bad["checks"][0]["passed"] = False
    _refused("EVIDENCE_FAILED", _record("SMOKING"), "record_evidence_pass", evidence=bad)
    _refused("EVIDENCE_UNUSABLE", _record("SMOKING"), "record_evidence_pass", evidence={"schema": 9})
    other = _evidence()
    other["manifest"][0]["sha256"] = "f" * 64
    _refused("MANIFEST_MISMATCH", _record("SMOKING"), "record_evidence_pass", evidence=other)


def test_sign_off_binds_the_evidence_digest():
    after = machine.transition(_evidenced(), "sign_off", evidence=_evidence(), signer="the owner")
    assert after["state"] == "SIGNED_OFF" and after["sign_off"] == {
        "signer": "the owner",
        "evidence_digest": after["evidence_digest"],
    }
    changed = _evidence()
    changed["checks"].append({"name": "extra", "passed": True})
    _refused("SIGN_OFF_STALE", _evidenced(), "sign_off", evidence=changed, signer="the owner")
    _refused("NOT_SIGNED_OFF", _evidenced(), "sign_off", evidence=_evidence(), signer=" ")


def test_publish_begins_only_with_tested_bytes(files, tmp_path):
    assert machine.transition(_signed(), "begin_publish", evidence=_evidence(), files=files)["state"] == "PUBLISHING"
    (tmp_path / "other").mkdir()
    other = tmp_path / "other" / "medulla-3.3.6-cp39-abi3-win_amd64.whl"
    other.write_bytes(b"not tested")
    _refused("NOT_TESTED_BYTES", _signed(), "begin_publish", evidence=_evidence(), files=[*files[:1], files[2], other])
    _refused("NOT_TESTED_BYTES", _signed(), "begin_publish", evidence=_evidence(), files=files[:2])
    _refused("NOT_TESTED_BYTES", _signed(), "begin_publish", evidence=_evidence(), files=[])
    record = _signed()
    record["commit"] = "b" * 40
    _refused("WRONG_COMMIT", record, "begin_publish", evidence=_evidence(), files=files)
    unsigned = _record("SIGNED_OFF")
    _refused("NOT_SIGNED_OFF", unsigned, "begin_publish", evidence=_evidence(), files=files)


def test_a_confirmed_upload_is_published(files):
    publishing = machine.transition(_signed(), "begin_publish", evidence=_evidence(), files=files)
    assert (
        machine.transition(publishing, "confirm_published", evidence=_evidence(), files=files)["state"] == "PUBLISHED"
    )
    _refused("NOT_TESTED_BYTES", publishing, "confirm_published", evidence=_evidence(), files=files[:1])


def test_an_interrupted_upload_returns_to_sign_off_with_the_same_bytes(files):
    publishing = machine.transition(_signed(), "begin_publish", evidence=_evidence(), files=files)
    back = machine.transition(publishing, "interrupt", reason="the network dropped")
    assert back["state"] == "SIGNED_OFF" and back["sign_off"] == publishing["sign_off"]
    assert machine.transition(back, "begin_publish", evidence=_evidence(), files=files)["state"] == "PUBLISHING"


@pytest.mark.parametrize("state", ["BUILT", "SMOKING", "EVIDENCED", "SIGNED_OFF"])
def test_withdraw_and_supersede_from_every_unpublished_state(state):
    assert machine.transition(_record(state), "withdraw", reason="x")["state"] == "WITHDRAWN"
    assert machine.transition(_record(state), "supersede", reason="y")["state"] == "SUPERSEDED"


def test_withdraw_from_built():
    assert machine.transition(_record("BUILT"), "withdraw")["state"] == "WITHDRAWN"


def test_withdraw_from_smoking():
    assert machine.transition(_record("SMOKING"), "withdraw")["state"] == "WITHDRAWN"


def test_withdraw_from_evidenced():
    assert machine.transition(_record("EVIDENCED"), "withdraw")["state"] == "WITHDRAWN"


def test_withdraw_from_signed_off():
    assert machine.transition(_record("SIGNED_OFF"), "withdraw")["state"] == "WITHDRAWN"


def test_supersede_from_built():
    assert machine.transition(_record("BUILT"), "supersede")["state"] == "SUPERSEDED"


def test_supersede_from_smoking():
    assert machine.transition(_record("SMOKING"), "supersede")["state"] == "SUPERSEDED"


def test_supersede_from_evidenced():
    assert machine.transition(_record("EVIDENCED"), "supersede")["state"] == "SUPERSEDED"


def test_supersede_from_signed_off():
    assert machine.transition(_record("SIGNED_OFF"), "supersede")["state"] == "SUPERSEDED"


# every pair the table does not list refuses and keeps the state


@pytest.mark.parametrize("state", machine.STATES)
@pytest.mark.parametrize("event", machine.EVENTS)
def test_every_illegal_pair_is_refused_and_keeps_the_state(state, event):
    record = _record(state)
    before = copy.deepcopy(record)
    if (state, event) in machine.TABLE:
        assert machine.next_state(state, event) == machine.TABLE[(state, event)]
        return
    _refused("ILLEGAL_TRANSITION", record, event, evidence=_evidence())
    assert record == before


def test_terminal_states_take_no_event_and_publishing_takes_no_withdraw():
    assert not [edge for edge in machine.TABLE if edge[0] in machine.TERMINAL]
    assert ("PUBLISHING", "withdraw") not in machine.TABLE and ("PUBLISHING", "supersede") not in machine.TABLE
    assert ("EVIDENCED", "start_smoke") not in machine.TABLE


# platform legs


@pytest.mark.spec("PIPE-RELEASE-R035.3")
def test_a_missing_required_platform_leg_fails_the_candidate():
    evidence = _evidence()
    evidence["legs"] = [leg for leg in evidence["legs"] if leg["platform"] != "win_amd64"]
    _refused("PLATFORM_LEG_MISSING", _record("SMOKING"), "record_evidence_pass", evidence=evidence)
    evidence = _evidence()
    evidence["manifest"] = [r for r in evidence["manifest"] if r["platform"] != "win_amd64"]
    evidence["legs"] = [leg for leg in evidence["legs"] if leg["platform"] != "win_amd64"]
    record = _record("SMOKING")
    record["manifest_digest"] = machine.manifest_digest(evidence["manifest"])  # sealed without the platform
    _refused("PLATFORM_LEG_MISSING", record, "record_evidence_pass", evidence=evidence)


@pytest.mark.spec("PIPE-RELEASE-R035.3")
def test_a_failed_leg_fails_the_candidate():
    evidence = _evidence()
    evidence["legs"][1]["passed"] = False
    _refused("PLATFORM_LEG_FAILED", _record("SMOKING"), "record_evidence_pass", evidence=evidence)


@pytest.mark.spec("PIPE-RELEASE-R035.3")
def test_an_extra_leg_never_replaces_a_required_one():
    evidence = _evidence()
    evidence["legs"] = [leg for leg in evidence["legs"] if leg["platform"] != "win_amd64"]
    evidence["legs"].append(
        {"platform": "macosx_11_0_arm64", "sha256": evidence["manifest"][0]["sha256"], "passed": True, "run": "x"}
    )
    _refused("PLATFORM_LEG_MISSING", _record("SMOKING"), "record_evidence_pass", evidence=evidence)


def test_the_exact_platform_tag_is_required_not_a_pattern():
    evidence = _evidence()
    for row in (*evidence["manifest"], *evidence["legs"]):
        if row["platform"] == "manylinux_2_28_x86_64":
            row["platform"] = "manylinux_2_38_x86_64"
    _refused("PLATFORM_LEG_MISSING", _record("SMOKING"), "record_evidence_pass", evidence=evidence)


def test_a_package_qualified_requirement_binds_one_package():
    record = machine.seal("c", COMMIT, _manifest(), ["medulla:win_amd64", "other:win_amd64"])
    _refused("PLATFORM_LEG_MISSING", {**record, "state": "SMOKING"}, "record_evidence_pass", evidence=_evidence())


# the state is data and one function writes it


@pytest.mark.spec("PIPE-RELEASE-R035.2")
def test_the_state_is_stored_and_transition_is_the_only_writer(tmp_path, files):
    path = tmp_path / "record.json"
    machine.save(path, _record("EVIDENCED"))
    assert machine.load(path)["state"] == "EVIDENCED"
    with pytest.raises(
        machine.Refusal
    ) as raised:  # bytes, evidence and legs all exist; the record says not yet signed off
        machine.transition(machine.load(path), "begin_publish", evidence=_evidence(), files=files)
    assert raised.value.code == "ILLEGAL_TRANSITION"
    source = Path(machine.__file__).parent
    writers = [
        p.name
        for p in source.glob("*.py")
        if re.search(r'\[\s*"state"\s*\]\s*=(?!=)|"state"\s*:\s*target', p.read_text())
    ]
    assert writers == ["candidate_machine.py"]


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        "{}",
        json.dumps({"schema": 2, "state": "bogus", "commit": "c", "history": [], "required_platforms": []}),
        json.dumps({"schema": 1, "state": "BUILT"}),
    ],
)
@pytest.mark.spec("PIPE-RELEASE-R035.2")
def test_a_record_without_a_valid_state_is_unreadable(tmp_path, content):
    path = tmp_path / "r.json"
    path.write_text(content)
    with pytest.raises(machine.Refusal) as raised:
        machine.load(path)
    assert raised.value.code == "CANDIDATE_RECORD_UNREADABLE"


def test_the_cli_runs_the_whole_path_and_persists_each_step(tmp_path, files):
    record, evidence, manifest = tmp_path / "record.json", tmp_path / "evidence.json", tmp_path / "manifest.json"
    evidence.write_text(json.dumps(_evidence()))
    manifest.write_text(json.dumps(_manifest()))
    preflight = tmp_path / "preflight.json"
    preflight.write_text(json.dumps(_preflight()))
    init = ["init", "--record", str(record), "--candidate-id", "c1", "--commit", COMMIT, "--manifest", str(manifest)]
    assert machine.main([*init, *itertools.chain.from_iterable(["--required", p] for p in PLATFORMS)]) == 0
    steps = [
        ("start_smoke", ["--evidence", str(preflight)]),
        ("record_evidence_pass", []),
        ("sign_off", ["--signer", "owner"]),
        ("begin_publish", [*map(str, files)]),
        ("confirm_published", [*map(str, files)]),
    ]
    for event, extra in steps:
        assert (
            machine.main(["advance", "--record", str(record), "--event", event, "--evidence", str(evidence), *extra])
            == 0
        )
    document = json.loads(record.read_text())
    assert document["state"] == "PUBLISHED" and [h["event"] for h in document["history"]] == [e for e, _ in steps]
    assert machine.main(["advance", "--record", str(record), "--event", "withdraw"]) == 1


# the two formal invariants, searched over every event sequence the table allows


def _reachable_publish(evidence: dict, files: list[Path], sealed: dict, depth: int = 6) -> list[list[str]]:
    """Every event sequence up to ``depth`` that reaches PUBLISHING; a sequence the guards refuse is dropped."""
    found, frontier = [], [(sealed, [])]
    for _ in range(depth):
        nxt = []
        for record, path in frontier:
            for event in machine.EVENTS:
                try:
                    after = machine.transition(
                        record,
                        event,
                        evidence=_preflight() if event == "start_smoke" else evidence,
                        files=files,
                        signer="owner",
                        reason="r",
                    )
                except machine.Refusal:
                    continue
                if after["state"] == "PUBLISHING":
                    found.append([*path, event])
                nxt.append((after, [*path, event]))
        frontier = nxt
    return found


@pytest.mark.spec("PIPE-RELEASE-R035.4")
def test_no_event_sequence_publishes_an_unevidenced_file(files, tmp_path):
    (tmp_path / "other").mkdir()
    other = tmp_path / "other" / "medulla-3.3.6-cp39-abi3-win_amd64.whl"
    other.write_bytes(b"not tested")
    tampered = [files[0], other, files[2]]
    assert _reachable_publish(_evidence(), tampered, _record("BUILT")) == []
    assert _reachable_publish(_evidence(), files, _record("BUILT"))  # the guard is not simply closed


@pytest.mark.spec("PIPE-RELEASE-R035.5")
def test_no_event_sequence_publishes_a_candidate_missing_a_required_platform(files):
    evidence = _evidence()
    evidence["legs"] = [leg for leg in evidence["legs"] if leg["platform"] != "win_amd64"]
    assert _reachable_publish(evidence, files, _record("BUILT")) == []


# every release tool binds to the one machine


@pytest.mark.spec("PIPE-RELEASE-R035.6")
def test_every_upload_path_calls_the_begin_publish_guard():
    root = Path(machine.__file__).parent
    uploaders = [
        p
        for p in root.glob("*.py")
        if re.search(r"\bupload\(", p.read_text()) and p.name != "publish.py" or p.name == "publish.py"
    ]
    assert [p.name for p in uploaders] == ["publish.py"]
    text = (root / "publish.py").read_text()
    recorded = text[text.index("def _publish_recorded") : text.index("def main(")]
    assert recorded.index('"begin_publish"') < recorded.index("upload(files")


# the ontology describes the same machine


def test_the_ontology_names_the_same_states_events_and_edges():
    graph = Graph().parse(Path(machine.__file__).parent / "ontology" / "candidate_machine.ttl")

    def camel(word: str) -> str:
        return "".join(part.capitalize() for part in word.lower().split("_"))

    assert set(graph.subjects(RDFS.subClassOf, KG.State)) == {RL[camel(s)] for s in machine.STATES}
    assert set(graph.subjects(RDFS.subClassOf, KG.Event)) == {RL[camel(e) + "Event"] for e in machine.EVENTS}
    assert set(graph.subjects(RDFS.subClassOf, KG.TerminalState)) == {RL[camel(s)] for s in machine.TERMINAL}
    edges = {
        (next(graph.objects(e, KG.fromState)), next(graph.objects(e, KG.firedBy)), next(graph.objects(e, KG.toState)))
        for e in graph.subjects(RDFS.subClassOf, KG.Transition)
    }
    assert edges == {(RL[camel(s)], RL[camel(e) + "Event"], RL[camel(t)]) for (s, e), t in machine.TABLE.items()}
    assert (RL.ReleaseCandidateMachine, RDFS.subClassOf, KG.StateMachine) in graph
    comment = str(next(graph.objects(RL.ReleaseCandidateTransitionRefused, RDFS.comment)))
    assert all(code in comment for code in machine.CODES)


@pytest.mark.spec("PIPE-RELEASE-R035.7")
@pytest.mark.parametrize(
    ("flag", "code"),
    [("clean", "CANDIDATE_BYTECODE"), ("rebuilt", "CANDIDATE_NOT_REPRODUCIBLE"), ("in_lock", "LOCK_HASH_MISMATCH")],
)
def test_a_smoke_never_starts_on_a_candidate_that_fails_its_preflight(flag, code):
    _refused(code, _record(), "start_smoke", evidence=_preflight(**{flag: False}))


@pytest.mark.spec("PIPE-RELEASE-R035.7")
def test_a_smoke_never_starts_without_a_preflight_that_covers_the_sealed_manifest():
    _refused("PREFLIGHT_MISSING", _record(), "start_smoke")
    _refused("PREFLIGHT_MISSING", _record(), "start_smoke", evidence={"schema": 1, "rows": []})
    short = _preflight()
    short["rows"] = short["rows"][:1]
    _refused("PREFLIGHT_MISSING", _record(), "start_smoke", evidence=short)
    unlocked = {**_preflight(), "lock_checked": False}
    _refused("LOCK_HASH_MISMATCH", _record(), "start_smoke", evidence=unlocked)
    stale = {**_preflight(), "lock_extra": ["medulla 3.3.6: abcdef012345"]}
    _refused("LOCK_HASH_MISMATCH", _record(), "start_smoke", evidence=stale)
