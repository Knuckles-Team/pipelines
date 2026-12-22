"""connector-pack-import: the pinned knowledge engine accepts and projects the connector's whole pack.

The knowledge engine imports what a connector serves as one pack: its tools,
skills, prompts, ontologies and source mappings. It refuses the whole pack for one
wrong entry. This gate finds that before a release, with the engine itself and
without a second copy of any of its rules:

1. It starts the connector's server offline, through each own start command, in
   the connector's own interpreter, and takes the pack the SDK builds from it.
2. It starts the engine that the same environment holds, on a private socket with
   an empty store, and imports the pack.
3. It waits until the engine has projected the imported pack into its graph. An
   import can succeed and the projection still fail, for example for a class whose
   parents exclude each other, and then nothing of the pack is served.
4. It prints each refusal of the engine unchanged, with the engine's version.

The engine is the one the connector's ``uv.lock`` pins. An environment that holds
another version is ``ENGINE_NOT_PINNED``: the verdict would be about an engine the
connector does not use.

A pack that the SDK cannot build is ``PACK_NOT_BUILT``, a start command that needs
settings is ``START_COMMAND_NOT_READABLE``, a pack that the engine imports but
cannot project is ``PROJECTION_FAILED``; all three are violations. The gate reaches
no network and no running engine, and it calls no tool of the connector.

What arbora writes to its own catalog after an import is not part of this gate.

Exit 0 when the engine accepts and projects every pack, 1 with one line per refusal, 2 when no
engine or no interpreter is there. ``--json`` prints the report as JSON, and
``--keep DIR`` leaves the captured packs in a directory.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import tempfile
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from pipelines_hooks.connector.offline_start import (
    OFFLINE_START,
    connector_python,
    isolated_environment,
    start_commands,
)
from pipelines_hooks.connector.served_tools import ENTRY_POINT_GROUP, TIMEOUT_SECONDS, connector_package
from pipelines_hooks.core.errors import CannotRun, Unavailable

GATE = "connector-pack-import"
MARKER = "PIPELINES-PACK-IMPORT:"
#: The surface of a connector that has no start command of its own.
DECLARED_SURFACE = "the declared connector"

PACK_NOT_BUILT = "PACK_NOT_BUILT"
START_COMMAND_NOT_READABLE = "START_COMMAND_NOT_READABLE"
ENGINE_NOT_PINNED = "ENGINE_NOT_PINNED"
PROJECTION_FAILED = "PROJECTION_FAILED"

#: Builds the pack of one server and writes it to the home: ``pack.bin`` and ``pack.json``.
CAPTURE = (
    r"""
import asyncio, importlib, json, sys
from pathlib import Path

"""
    + OFFLINE_START
    + r"""
package, connector, home, start = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]

from scion_sdk.artifacts.pack import build_content_pack
from scion_sdk.artifacts.prompts import PromptArtifactKind
from scion_sdk.artifacts.resources import ResourceArtifactKind
from scion_sdk.artifacts.skills import SkillArtifactKind
from scion_sdk.artifacts.tools import ToolArtifactKind
from scion_sdk.ports.errors import MalformedArtifactError
from scion_sdk.ports.session import TransportEndpoint
from scion_sdk.transports.mcp import McpTransport

if start:
    server = started_server(start[0], start[1], home)
else:
    from scion_sdk.connector import build_server
    confine(home)
    server = build_server(package, command_args=OFFLINE)[1]

async def capture():
    folder = Path(importlib.import_module(package).__file__).parent / "prompts"
    prompts = {path.stem: path for path in sorted(folder.glob("*.json")) if not path.name.startswith("_")}
    kinds = (ToolArtifactKind(), SkillArtifactKind(), PromptArtifactKind(prompts), ResourceArtifactKind())
    async with McpTransport().session(TransportEndpoint(in_process=server)) as session:
        return await build_content_pack(session, connector=connector, kinds=kinds)

try:
    pack = asyncio.run(capture())
except MalformedArtifactError as refused:
    print("PIPELINES-PACK-IMPORT:" + json.dumps({"refused": str(refused)}))
else:
    Path(home, "pack.bin").write_bytes(pack.archive.data)
    Path(home, "pack.json").write_text(json.dumps({
        "connector": pack.connector,
        "version": pack.server_package_version,
        "server": pack.archive.server.model_dump(mode="json"),
        "entries": [entry.model_dump(mode="json") for entry in pack.archive.entries],
    }))
    print("PIPELINES-PACK-IMPORT:" + json.dumps({"entries": len(pack.archive.entries)}))
"""
)

#: Starts the environment's own engine on a private socket and imports the captured pack.
IMPORT = r"""
import asyncio, hashlib, importlib.metadata, json, os, secrets, subprocess, sys, time
from pathlib import Path

home = Path(sys.argv[1])
MARKER = "PIPELINES-PACK-IMPORT:"
version = importlib.metadata.version("medulla")
if len(sys.argv) > 2 and sys.argv[2] == "--version":
    print(MARKER + json.dumps({"engine": version}))
    raise SystemExit(0)

from medulla.client import EngineResponseError, MedullaClient, SyncMedullaClient
from medulla.connector_pack import ConnectorPackArchive, ConnectorPackClient, connector_pack_import_key, pack_digest
from medulla.generated.connector_pack import McpCatalogSnapshotBinding, PackEntry, PackProducer
from medulla.server_binary import resolve_server_binary

TENANT, SYSTEM, IMPORTER = "tenant:pack-check", "service:pack-check", "service:pack-importer"
AUDIENCE, POLICY, ROLE = "medulla", "policy:current", "pack-check-admin"
secret, signer_key, data_key = (secrets.token_hex(32) for _ in range(3))
socket_path = str(home / "engine.sock")

def claims(agent, roles, scopes):
    return {"principal": agent, "agent_id": agent, "tenant": TENANT, "audience": AUDIENCE, "roles": roles,
            "scopes": scopes, "policy_version": POLICY, "delegation": []}

def body_context(key):
    bound = "bound-by-engine"
    return {"request_id": 1, "principal": bound, "caller_principal": bound, "attempt_nonce": "00" * 32,
            "tenant_id": TENANT, "actor_scope": bound, "purpose_id": bound, "policy_revision": bound,
            "policy_digest": "sha256:" + "00" * 32, "policy_decision_id": bound, "idempotency_key": key,
            "created_at_ms": 1}

def start_engine(log):
    (home / "security").mkdir()
    signer = dict(allowed_roles=["pack-admin", ROLE], may_grant_system=True)
    signer["key"] = signer_key
    env = {"HOME": str(home), "TMPDIR": str(home), "PATH": os.environ.get("PATH", os.defpath),
           "GRAPH_SERVICE_AUTH_SECRET": secret, "MEDULLA_AUDIENCE": AUDIENCE, "MEDULLA_TENANT": TENANT,
           "MEDULLA_POLICY_VERSION": POLICY, "MEDULLA_REQUIRE_OIDC": "false",
           "MEDULLA_SECURITY_STATE_DIR": str(home / "security"), "MEDULLA_ENCRYPTION_KEY": data_key,
           "MEDULLA_SIGNER_KEYS_JSON": json.dumps({SYSTEM: signer})}
    command = [resolve_server_binary(), "--socket-path", socket_path, "--persist-dir", str(home / "data")]
    return subprocess.Popen(command, env=env, stdout=log, stderr=log)

def provision(engine, log_path):
    deadline = time.monotonic() + 60  # a loaded shared runner starts the engine slowly
    while not os.path.exists(socket_path):
        if engine.poll() is not None or time.monotonic() > deadline:
            raise RuntimeError("the engine did not start: " + log_path.read_text(errors="replace")[-400:])
        time.sleep(0.05)
    def system(roles, scopes):
        return SyncMedullaClient.connect(
            socket_path=socket_path, auth_secret=secret, verified_context=claims(SYSTEM, roles, scopes))
    client = system([], ["security:bootstrap"])
    client.consensus.bootstrap_system_identity(agent_id=SYSTEM, signer_id=SYSTEM, signer_key=signer_key)
    client.close()
    client = system(["system"], ["*"])
    client.rbac.add_role(ROLE)
    client.rbac.add_grant(ROLE, "All", "Admin", "Allow")
    client.consensus.register_identity(
        IMPORTER, "Agent", [], ["pack-admin", ROLE], signer_id=SYSTEM, signer_key=signer_key)
    client.close()

async def operate(client, op, request, key):
    return await client._send("ConnectorPack", {"op": {"op": op, "request": request}}, None, idempotency_key=key)

async def import_as(client, pack, archive, importer):
    "Bind the connector to ``importer`` and import; the raw answer, so an unknown refusal code stays readable."
    connector = pack["connector"]
    key = "pack-check:bind:" + importer
    await operate(client, "bind", {"context": body_context(key), "connector": connector, "importer": importer}, key)
    catalog = McpCatalogSnapshotBinding(
        configuration_revision=1, catalog_generation=1, snapshot_digest="0" * 64, child_connection_generation=1,
        authorization_scope_digest="1" * 64)
    blob = await ConnectorPackClient(client).upload_archive(archive, operation_key="pack-check:archive:" + importer)
    index = archive.index(connector=connector, blob_digest=blob, server_package_version=pack["version"],
                          producer=PackProducer(name="connector-pack-import", version="1"), catalog=catalog)
    key = connector_pack_import_key(connector, pack_digest(connector, catalog, archive.server, archive.entries), None)
    request = {"context": body_context(key), "allow_mass_withdrawal": False,
               "index": index.model_dump(mode="json", exclude_unset=True, exclude_none=True)}
    return await operate(client, "import", request, key)

async def projected(client, connector):
    "The engine's final projection state of the imported pack."
    request = {"connector": connector, "tenant_id": TENANT}
    deadline = time.monotonic() + 180  # a loaded host needs up to half a minute for one pack
    while True:
        status = await client._send("ConnectorPack", {"op": {"op": "status", "request": request}}, None)
        state = status["projection"]
        if state["projection"] in ("applied", "failed", "none"):  # none: a pack without a schema
            return state
        if time.monotonic() > deadline:
            raise TimeoutError("the projection is still " + state["projection"])
        await asyncio.sleep(0.25)

async def import_pack():
    pack = json.loads((home / "pack.json").read_text())
    archive = ConnectorPackArchive(
        (home / "pack.bin").read_bytes(), PackEntry.model_validate(pack["server"]),
        tuple(PackEntry.model_validate(entry) for entry in pack["entries"]))
    client = await MedullaClient.connect(
        socket_path=socket_path, auth_secret=secret, verified_context=claims(IMPORTER, ["pack-admin", ROLE], ["*"]))
    try:
        # Engines up to 3.3.5 bind the digest of the principal, later ones the agent itself.
        names = ("principal:sha256:" + hashlib.sha256(IMPORTER.encode()).hexdigest(), IMPORTER)
        for name in names:
            try:
                answer = await import_as(client, pack, archive, name)
            except EngineResponseError as refused:
                if "INVALID_IMPORTER" not in str(refused) or name == names[-1]:
                    raise
                continue
            if {item["code"] for item in answer.get("violations", ())} != {"IMPORTER_MISMATCH"}:
                break
        if answer["result"] != "rejected":
            answer["projection"] = await projected(client, pack["connector"])
        return answer
    finally:
        await client.close()

log_path = home / "engine.log"
with log_path.open("wb") as log:
    engine = start_engine(log)
    try:
        provision(engine, log_path)
        try:
            answer = asyncio.run(import_pack())
        except EngineResponseError as refused:
            answer = {"result": "rejected", "violations": [{"code": "IMPORT_REFUSED", "detail": str(refused)}]}
        except TimeoutError as late:
            last = " | ".join(log_path.read_text(errors="replace").splitlines()[-3:])
            raise RuntimeError(str(late) + "; last lines of the engine: " + last[-300:])
    finally:
        engine.terminate()
        try:
            engine.wait(timeout=20)
        except subprocess.TimeoutExpired:
            engine.kill()
            engine.wait(timeout=10)
print(MARKER + json.dumps({"engine": version, "result": answer["result"], "violations": answer.get("violations", []),
                           "projection": answer.get("projection")}))
"""


@dataclass(frozen=True)
class Refusal:
    """One reason why the pack of one surface is not accepted."""

    surface: str
    code: str
    uri: str
    detail: str

    @property
    def line(self) -> str:
        """The one printed line of the refusal."""
        where = f" {self.uri}:" if self.uri else ""
        return f"{GATE}: {self.surface}: {self.code}:{where} {self.detail}"


@dataclass(frozen=True)
class Verdict:
    """The engine's answer for the pack of one surface."""

    surface: str
    entries: int
    refusals: tuple[Refusal, ...]


def _run(command: Sequence[str], *, cwd: str, env: Mapping[str, str], what: str) -> dict[str, Any]:
    """The marked payload a child script prints; ``CannotRun`` with its last error line when it prints none."""
    try:
        done = subprocess.run(
            command, cwd=cwd, env=env, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, check=False
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unavailable(f"{GATE}: {what}: {exc}")
    lines = [line for line in done.stdout.splitlines() if line.startswith(MARKER)]
    if done.returncode or not lines:
        reason = (done.stderr.strip().splitlines() or ["no output"])[-1][:600]
        raise CannotRun(f"{GATE}: {what}: {reason}")
    return dict(json.loads(lines[-1][len(MARKER) :]))


def pinned_engine(root: Path) -> str:
    """The engine version the connector's lock pins."""
    lock = root / "uv.lock"
    if not lock.is_file():
        raise CannotRun(f"{GATE}: no uv.lock, so no pinned engine version")
    packages = tomllib.loads(lock.read_text(encoding="utf-8")).get("package", [])
    versions = {str(item.get("version")) for item in packages if item.get("name") == "medulla"}
    if len(versions) != 1:
        raise CannotRun(f"{GATE}: uv.lock pins {len(versions)} versions of the engine package, expected one")
    return versions.pop()


def installed_engine(python: str, root: Path) -> str:
    """The engine version of the connector's environment; ``CannotRun`` unless it is the pinned one."""
    pinned = pinned_engine(root)
    with tempfile.TemporaryDirectory() as home:
        env = isolated_environment(root, home)
        found = _run(
            [python, "-c", IMPORT, home, "--version"], cwd=home, env=env, what="cannot read the engine version"
        )
    if found["engine"] != pinned:
        raise CannotRun(
            f"{GATE}: {ENGINE_NOT_PINNED}: the environment holds engine {found['engine']}, uv.lock pins {pinned}; "
            "run uv sync"
        )
    return pinned


def connector_name(root: Path) -> str:
    """The name of the connector's one entry point, which is the connector identity of its pack."""
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    return str(next(iter(project["entry-points"][ENTRY_POINT_GROUP])))


def projection_refusals(surface: str, state: Mapping[str, Any] | None) -> tuple[Refusal, ...]:
    """The refusal of a failed projection; ``CannotRun`` when the engine reported no final state."""
    if state is None or state.get("projection") not in ("applied", "failed", "none"):
        raise CannotRun(f"{GATE}: the engine gave no final state of the projection")
    if state["projection"] != "failed":  # "none": the pack holds nothing to project
        return ()
    code, detail = str(state.get("code") or ""), str(state.get("detail") or "")
    reason = detail if detail.startswith(code) else f"{code}: {detail}"
    return (Refusal(surface, PROJECTION_FAILED, "", reason or "the engine gave no reason"),)


def judge(root: Path, package: str, python: str, start: tuple[str, str] | None, keep: Path | None = None) -> Verdict:
    """Build the pack of one surface and let the engine judge it."""
    surface = start[0] if start else DECLARED_SURFACE
    with tempfile.TemporaryDirectory() as home:
        env = isolated_environment(root, home)
        command = [python, "-c", CAPTURE, package, connector_name(root), home, *(start or ())]
        try:
            built = _run(command, cwd=home, env=env, what="the server did not start offline without settings")
        except Unavailable:
            raise
        except CannotRun as exc:
            return Verdict(surface, 0, (Refusal(surface, START_COMMAND_NOT_READABLE, "", str(exc)),))
        if "refused" in built:
            return Verdict(surface, 0, (Refusal(surface, PACK_NOT_BUILT, "", str(built["refused"])),))
        if keep is not None:
            target = keep / surface.replace(" ", "-")
            target.mkdir(parents=True, exist_ok=True)
            for name in ("pack.bin", "pack.json"):
                shutil.copyfile(Path(home, name), target / name)
        answer = _run([python, "-c", IMPORT, home], cwd=home, env=env, what="the engine gave no verdict")
    refusals = tuple(
        Refusal(surface, str(item["code"]), str(item.get("uri") or ""), str(item.get("detail") or ""))
        for item in answer["violations"]
    )
    if answer["result"] == "rejected":
        if not refusals:
            raise CannotRun(f"{GATE}: the engine rejected the pack without a reason")
        return Verdict(surface, int(built["entries"]), refusals)
    return Verdict(surface, int(built["entries"]), (*refusals, *projection_refusals(surface, answer.get("projection"))))


def main(argv: list[str]) -> int:
    """One line per refusal, exit 1 on any; ``--json`` prints the report as JSON."""
    parser = argparse.ArgumentParser(prog=GATE, description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--keep", type=Path, help="write each captured pack into this directory")
    args, _ = parser.parse_known_args(argv)
    package = connector_package(args.root)
    if package is None:
        print(f"{GATE}: no {ENTRY_POINT_GROUP} entry point; not a connector, pass")
        return 0
    python = connector_python(args.root)
    engine = installed_engine(python, args.root)
    starts: list[tuple[str, str] | None] = list(start_commands(args.root)) or [None]
    verdicts = [judge(args.root, package, python, start, args.keep) for start in starts]
    refusals = [refusal for verdict in verdicts for refusal in verdict.refusals]
    if args.as_json:
        print(json.dumps({"connector": package, "engine": engine, "verdicts": [asdict(v) for v in verdicts]}))
        return 1 if refusals else 0
    for verdict in verdicts:
        state = "refused" if verdict.refusals else "accepted"
        print(f"{GATE}: {verdict.surface}: {verdict.entries} entries {state} by engine {engine} (pinned in uv.lock)")
    for refusal in refusals:
        print(refusal.line)
    return 1 if refusals else 0
