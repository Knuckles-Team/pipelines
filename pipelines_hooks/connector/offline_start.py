"""Start a connector's own server offline, in the connector's own interpreter.

The gates that judge what a connector serves share this module: the start
commands of a connector, its interpreter, the environment of the child process
and :data:`OFFLINE_START`, the source text a probe script holds to call a start
command and take the server it is about to run. The child reaches no network,
opens no port, starts no process and writes only into its temporary home.
"""

from __future__ import annotations

import os
import subprocess
import tomllib
from pathlib import Path

from pipelines_hooks.connector.served_tools import ENTRY_POINT_GROUP, TIMEOUT_SECONDS, interpreter
from pipelines_hooks.core.errors import Unavailable

#: The function name of a connector's own start command, and the SDK's shared one.
START_FUNCTION = "mcp_server"
SDK_START = "scion_sdk.cli:serve"

#: Probe source: ``OFFLINE``, ``confine`` and ``started_server``. The probe imports ``importlib`` and ``sys``.
OFFLINE_START = r'''OFFLINE = ["--transport", "stdio", "--auth-type", "none"]

def confine(home):
    """Refuse a network, a port, a child process and every write outside ``home`` for this process."""
    import os
    allowed = (os.path.realpath(home) + os.sep, os.devnull)
    writing = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
    changing = {"os.mkdir", "os.remove", "os.rmdir", "os.rename", "os.link", "os.symlink", "os.truncate",
                "os.chmod", "os.chown", "os.utime", "shutil.rmtree"}
    leaving = {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto", "subprocess.Popen",
               "os.system", "os.exec", "os.posix_spawn", "os.fork", "os.forkpty"}
    def check(event, args):
        if event in leaving:
            raise OSError("the gate starts a server offline and alone: " + event + " refused")
        if event == "open" and not (args[2] or 0) & writing or event != "open" and event not in changing:
            return
        for path in args[:2] if event in ("os.rename", "os.link") else args[:1]:
            if isinstance(path, (str, bytes)) and not os.path.realpath(os.fsdecode(path)).startswith(allowed):
                raise PermissionError("the gate starts a server that writes nothing: " + os.fsdecode(path))
    sys.addaudithook(check)

def started_server(script, target, home):
    """The server a start command runs: the command is called, and its run call hands the server over."""
    from fastmcp import FastMCP
    confine(home)
    held = []
    def hold(server, *args, **kwargs):
        held.append(server)
        raise SystemExit(0)
    async def hold_async(server, *args, **kwargs):
        hold(server)
    FastMCP.run, FastMCP.run_async = hold, hold_async
    sys.argv = [script, *OFFLINE]
    module, _, function = target.partition(":")
    try:
        getattr(importlib.import_module(module), function)()
    except SystemExit:
        pass
    if not held:
        raise RuntimeError("the start command " + script + " ran no server")
    return held[0]
'''


def start_commands(root: Path) -> list[tuple[str, str]]:
    """The console scripts that start a server the connector builds itself: name and target.

    A script with the connector's name counts when no script names a start
    function: beside one it is a command-line tool.
    """
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8")).get("project", {})
    declared = project.get("entry-points", {}).get(ENTRY_POINT_GROUP, {})
    scripts = sorted(project.get("scripts", {}).items())
    own = [(name, target) for name, target in scripts if target.endswith(f":{START_FUNCTION}")]
    if own or SDK_START in dict(scripts).values():
        return own
    return [(name, target) for name, target in scripts if name in declared]


def isolated_environment(root: Path, home: str) -> dict[str, str]:
    """The environment of a started server: an empty home and none of the caller's settings."""
    return {
        "HOME": home,
        "TMPDIR": home,
        "PATH": os.environ.get("PATH", os.defpath),
        "PYTHONPATH": str(root.resolve()),
        "PYTHONDONTWRITEBYTECODE": "1",
    }


def connector_python(root: Path) -> str:
    """The path of the connector's interpreter, so a start command needs neither uv nor the repository as its directory."""
    python = interpreter(root)
    command = [*python, "-c", "import sys; print(sys.executable)"]
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise Unavailable(f"SERVER_UNBUILDABLE: cannot start the connector interpreter: {exc}")
    return python[0] if len(python) == 1 else done.stdout.strip()
