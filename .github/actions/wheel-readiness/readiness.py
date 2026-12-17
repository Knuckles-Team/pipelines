"""Fail-closed public-index installability proof for exact Python wheel bytes."""

from __future__ import annotations

import argparse
import configparser
import email.parser
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import warnings
import zipfile
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import unquote, urlsplit

# The checker venv uses pip's vendored parser; project tests use the locked
# packaging dependency. Isolated execution (-I) prevents caller import overrides.
try:
    from pip._vendor.packaging.markers import default_environment
    from pip._vendor.packaging.requirements import Requirement
    from pip._vendor.packaging.specifiers import SpecifierSet
    from pip._vendor.packaging.tags import sys_tags
    from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename
    from pip._vendor.packaging.utils import parse_sdist_filename as parse_sdist_filename
    from pip._vendor.packaging.version import Version
except ImportError:
    from packaging.markers import default_environment
    from packaging.requirements import Requirement
    from packaging.specifiers import SpecifierSet
    from packaging.tags import sys_tags
    from packaging.utils import canonicalize_name, parse_wheel_filename
    from packaging.utils import parse_sdist_filename as parse_sdist_filename
    from packaging.version import Version

PUBLIC_INDEX = "https://pypi.org/simple"
# Profiles proven concurrently; bounded so a runner never fans out unboundedly.
PROFILE_WORKERS = 4
ADVERTISED = {"mcp", "agent", "all"}
SOURCE_BUILD_ENV = "READINESS_SOURCE_BUILDS"
# PIPE-RELEASE-R019.2: a connector wheel names its source commit; any non-empty value requires it.
SOURCE_COMMIT_ENV = "READINESS_REQUIRE_SOURCE_COMMIT"
COMMIT_DIGEST = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
MAX_URL_LABEL = 32
MAX_URL_LENGTH = 2048
# PIPE-RELEASE-R019.4: the one declared connector identity; its module is the connector's own import package.
CONNECTOR_GROUP = "scion_sdk.connector"


def sibling(name: str):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    require(spec is not None and spec.loader is not None, "missing readiness checker module")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def identity() -> dict:
    source = os.environ.get("SOURCE_COMMIT", "")
    contract = os.environ.get("PIPELINES_CONTRACT_COMMIT", "")
    for commit in (source, contract):
        require(bool(re.fullmatch(r"[0-9a-f]{40}", commit)), "missing source/contract identity")
    for directory, expected in ((Path.cwd(), source), (Path(".pipeline-contract"), contract)):
        actual = subprocess.check_output(["git", "-C", str(directory), "rev-parse", "HEAD"], text=True).strip()
        require(actual == expected, "source or contract identity changed")
    return {"source_commit": source, "contract_commit": contract}


def valid_profile_names(items: list) -> bool:
    return all(
        isinstance(item, str) and re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?", item) for item in items
    )


def source_build_allowance(project: Path | None = None) -> list[str]:
    """Named dependencies the consumer repo lets readiness build from source.

    Declared in the consumer's ``pyproject.toml`` as
    ``[tool.pipelines] allow-source-build = ["name", ...]``; empty by default.
    Only exact distribution names are accepted, never a wildcard, so the
    wheel-only rule still holds for every package the list does not name.
    """
    path = (project or Path.cwd()) / "pyproject.toml"
    if not path.is_file():
        return []
    try:
        data = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError as error:
        raise ValueError("pyproject.toml is not valid TOML") from error
    contract_root = Path(__file__).resolve().parents[3]
    if str(contract_root) not in sys.path:
        sys.path.insert(0, str(contract_root))
    from pipelines_hooks.connector.project import source_build_allowance as shared_source_build_allowance

    try:
        return shared_source_build_allowance(data)
    except RuntimeError as error:
        raise ValueError(str(error)) from error


def profiles(raw: str, extras: list[str]) -> list[str]:
    selected = json.loads(raw)
    require(isinstance(selected, list), "runtime profiles must be a JSON array")
    require(valid_profile_names(selected), "invalid runtime profile name")
    require(valid_profile_names(extras), "invalid wheel extra name")
    selected = [canonicalize_name(item) for item in selected]
    extras = [canonicalize_name(item) for item in extras]
    require("base" not in extras, "wheel extra uses reserved base profile name")
    require(len(set(selected)) == len(selected), "duplicate runtime profile")
    require(set(selected) <= {"base", *extras}, "unknown runtime extra")
    return sorted({"base", *ADVERTISED.intersection(extras), *selected})


def declared_extras(message) -> list[str]:
    versions = message.get_all("Metadata-Version", [])
    require(len(versions) == 1, "missing/duplicate metadata version")
    require(bool(re.fullmatch(r"[12]\.[0-9]+", versions[0])), "unsupported metadata version")
    raw = message.get_all("Provides-Extra", [])
    require(valid_profile_names(raw), "invalid Provides-Extra name")
    normalized = [canonicalize_name(extra) for extra in raw]
    if Version(versions[0]) >= Version("2.3"):
        require(raw == normalized, "Provides-Extra must be normalized in metadata 2.3+")
        require(len(set(normalized)) == len(normalized), "duplicate Provides-Extra declaration")
    elif raw != normalized or len(set(normalized)) != len(normalized):
        warnings.warn("legacy Provides-Extra aliases/collisions normalized for comparison", stacklevel=2)
    return list(dict.fromkeys(normalized))


def project_urls(message) -> list[tuple[str, str]]:
    """Every ``Project-URL`` of the METADATA as ``(label, url)``."""
    return [
        (label.strip(), url.strip())
        for label, _, url in (value.partition(",") for value in message.get_all("Project-URL", []) if isinstance(value, str))
    ]


def validate_project_urls(message) -> None:
    """Apply the rules PyPI applies to every Project-URL: a label of at most 32 characters and an http(s) URL with a host."""
    for label, url in project_urls(message):
        require(bool(label) and len(label) <= MAX_URL_LABEL, f"the Project-URL label {label!r} is empty or longer than {MAX_URL_LABEL} characters")
        parts = urlsplit(url)
        require(
            len(url) <= MAX_URL_LENGTH and parts.scheme in ("http", "https") and bool(parts.netloc) and not any(c.isspace() for c in url),
            f"the Project-URL {label!r} is not a valid http(s) URL: {url[:80]!r}",
        )


def source_commit(message) -> str:
    """The one 40 or 64 lowercase hex digest the wheel's ``Commit`` Project-URL (``<Source>/commit/<digest>``) names."""
    urls = project_urls(message)
    commits = [url for label, url in urls if label.lower() == "commit"]
    sources = [url for label, url in urls if label.lower() == "source"]
    require(len(commits) == 1, "a connector wheel must carry exactly one Commit Project-URL")
    require(len(sources) == 1, "a connector wheel must carry exactly one Source Project-URL")
    repository, separator, digest = commits[0].rpartition("/commit/")
    require(bool(separator) and repository == sources[0], "the Commit Project-URL is not <Source>/commit/<digest>")
    require(bool(COMMIT_DIGEST.fullmatch(digest)), "the Commit Project-URL is not a 40 or 64 hex commit digest")
    for label, url in urls:
        if label.lower() == "tag":
            require(url.startswith(f"{sources[0]}/releases/tag/"), "the Tag Project-URL is not <Source>/releases/tag/<tag>")
    return digest


def own_packages(entry_points: str) -> set[str]:
    """The top-level import names the wheel's own ``scion_sdk.*`` entry points declare (no hand-kept list)."""
    parser = configparser.ConfigParser(interpolation=None, delimiters=("=",))
    parser.optionxform = str
    try:
        parser.read_string(entry_points)
    except configparser.Error:
        require(False, "unreadable entry_points.txt")
    require(
        parser.has_section(CONNECTOR_GROUP) and bool(parser.items(CONNECTOR_GROUP)),
        "a connector wheel declares a scion_sdk.connector entry point",
    )
    found = set()
    for group in parser.sections():
        if group == CONNECTOR_GROUP or group.startswith("scion_sdk."):
            for _, value in parser.items(group):
                module = value.split(":", 1)[0].strip().split(".", 1)[0]
                if module.isidentifier():
                    found.add(module)
    return found


def require_own_top_level(names: list[str], dist_info: str, entry_points: str) -> None:
    """Every top-level entry of a connector wheel is its own import package or its own dist-info."""
    allowed = own_packages(entry_points)
    top = {item.split("/", 1)[0] for item in names if item and not item.endswith("/")}
    top |= {item.split("/", 1)[0] for item in names if item.endswith("/")}
    data = dist_info.removesuffix(".dist-info") + ".data"
    stray = sorted(
        entry for entry in top if entry not in (dist_info, data) and entry.removesuffix(".py") not in allowed
    )
    require(not stray, "a connector wheel installs only its own package; stray top-level: " + ", ".join(stray[:8]))
    require(
        any(entry.removesuffix(".py") in allowed for entry in top), "the declared connector package is not in the wheel"
    )


def metadata(path: Path, context: dict | None = None) -> dict:
    name, version, _, tags = parse_wheel_filename(path.name)
    context = context or observed_context()
    require(
        bool({str(tag) for tag in tags}.intersection(context["tags"])),
        "wheel needs proof on its target interpreter/platform",
    )
    with zipfile.ZipFile(path) as wheel:
        names = wheel.namelist()
        records = [item for item in names if item.endswith(".dist-info/METADATA")]
        require(len(names) == len(set(names)) and len(records) == 1, "ambiguous wheel metadata")
        message = email.parser.BytesParser().parsebytes(wheel.read(records[0]))
        dist_info = records[0].split("/", 1)[0]
        points = f"{dist_info}/entry_points.txt"
        entry_points = wheel.read(points).decode("utf-8") if points in names else ""
    require(len(message.get_all("Name", [])) == 1, "missing/duplicate package name")
    require(len(message.get_all("Version", [])) == 1, "missing/duplicate package version")
    require(canonicalize_name(message["Name"]) == name, "wheel name disagrees with metadata")
    require(Version(message["Version"]) == version, "wheel version disagrees with metadata")
    require(
        Version(context["environment"]["python_full_version"]) in SpecifierSet(message.get("Requires-Python", "")),
        "wheel does not support the readiness interpreter",
    )
    validate_project_urls(message)
    if os.environ.get(SOURCE_COMMIT_ENV):
        source_commit(message)
        require_own_top_level(names, dist_info, entry_points)
    requirements = message.get_all("Requires-Dist", [])
    for raw in requirements:
        require(Requirement(raw).url is None, "direct URL dependency is forbidden")
    return {
        "name": name,
        "version": str(version),
        "requires_python": str(SpecifierSet(message.get("Requires-Python", ""))),
        "provides_extra": declared_extras(message),
        "requires_dist": requirements,
    }


def clean_environment(home: Path, wheel: Path, source_builds: Sequence[str] = ()) -> dict[str, str]:
    # No index, proxy, certificate, source, constraint, Python, or user config
    # inherited from the caller. pip's null config disables even global config.
    return {
        "PATH": os.defpath,
        "HOME": str(home),
        "USERPROFILE": str(home),
        "PIP_CONFIG_FILE": os.devnull,
        "PYTHONNOUSERSITE": "1",
        "READINESS_ROOT_WHEEL": str(wheel),
        SOURCE_BUILD_ENV: ",".join(source_builds),
        **({"SYSTEMROOT": os.environ["SYSTEMROOT"]} if "SYSTEMROOT" in os.environ else {}),
    }


def validate_report(
    report: dict,
    wheel: Path,
    root: dict,
    profile: str,
    expected_digest: str | None = None,
    context: dict | None = None,
    root_uri: str | None = None,
    source_builds: Sequence[str] = (),
) -> None:
    context = context or observed_context()
    require(report.get("version") == "1", "unsupported resolver report")
    require(report.get("pip_version") == sibling("bootstrap").PIN["version"], "unreviewed resolver version")
    require(report.get("environment") == context["environment"], "resolver interpreter/markers changed")
    installs = report.get("install")
    require(isinstance(installs, list) and bool(installs), "empty resolver proof")
    packages = {}
    roots = 0
    for item in installs:
        data = item["metadata"]
        require(
            Version(context["environment"]["python_full_version"]) in SpecifierSet(data.get("requires_python", "")),
            "dependency does not support the readiness interpreter",
        )
        name = canonicalize_name(data["name"])
        require(name not in packages, "duplicate resolved package")
        packages[name] = data
        download = item["download_info"]
        url = urlsplit(download["url"])
        hashes = download["archive_info"]["hashes"]
        require(bool(re.fullmatch(r"[0-9a-f]{64}", hashes.get("sha256", ""))), "missing artifact hash")
        if name == root["name"]:
            roots += 1
            require(download["url"] == (root_uri or wheel.as_uri()), "resolver replaced the root wheel")
            require(hashes["sha256"] == (expected_digest or digest(wheel)), "root wheel digest mismatch")
            require(data["version"] == root["version"], "root wheel version mismatch")
            require(
                str(SpecifierSet(data.get("requires_python", ""))) == root["requires_python"],
                "root Python requirement changed",
            )
            require(data.get("requires_dist", []) == root["requires_dist"], "root requirements changed")
        else:
            require(not item.get("is_direct", False), "direct dependency in resolution")
            require(url.scheme == "https" and url.hostname == "files.pythonhosted.org", "non-public artifact")
            require(
                url.port in (None, 443) and url.username is None and url.password is None, "invalid artifact origin"
            )
            if name in source_builds:
                filename = unquote(url.path.rsplit("/", 1)[-1])
                require(
                    filename.endswith(".whl") or parse_sdist_filename(filename)[0] == name,
                    "allowed source build is not that package's source archive",
                )
            else:
                require(url.path.endswith(".whl"), "source dependencies cannot prove wheel readiness")
        for raw in data.get("requires_dist", []):
            require(Requirement(raw).url is None, "transitive direct URL dependency")
    require(roots == 1, "exactly one root wheel required")
    check_closure(packages, root["name"], profile, report["environment"])


def check_closure(packages: dict, root: str, profile: str, environment: dict, *, root_extra: str | None = None) -> None:
    extra = root_extra if root_extra is not None else ("" if profile == "base" else profile)
    pending = [(root, canonicalize_name(extra))]
    visited = set()
    while pending:
        name, extra = pending.pop()
        if (name, extra) in visited:
            continue
        visited.add((name, extra))
        package = packages[name]
        available = {canonicalize_name(value) for value in package.get("provides_extra", [])}
        require(not extra or extra in available, "unknown transitive extra")
        for raw in package.get("requires_dist", []):
            req = Requirement(raw)
            if req.marker and not req.marker.evaluate({**environment, "extra": extra}):
                continue
            dependency = canonicalize_name(req.name)
            require(dependency in packages, "missing transitive runtime dependency")
            require(Version(packages[dependency]["version"]) in req.specifier, "unsatisfied runtime constraint")
            pending.extend((dependency, canonicalize_name(item)) for item in {"", *req.extras})


def resolve(
    wheel: Path, root: dict, selected: list[str], scratch: Path, source_builds: Sequence[str] = ()
) -> list[dict]:
    resolver = Path(__file__).with_name("resolve.py").resolve()
    bootstrap = sibling("bootstrap")
    pinned_wheel = Path(sys.prefix) / bootstrap.PIN["filename"]
    bootstrap.verify_pin(pinned_wheel)

    def prove(profile: str) -> dict:
        home = scratch / profile
        home.mkdir()
        env = clean_environment(home, wheel, source_builds)
        venv = home / "venv"
        python = bootstrap.create(venv, pinned_wheel)
        report_path = home / "report.json"
        target = str(wheel) + (f"[{profile}]" if profile != "base" else "")
        subprocess.run(
            [
                str(python),
                "-I",
                str(resolver),
                "install",
                "--ignore-installed",
                "--no-cache-dir",
                # The venv is discarded and never imported: bytecode compilation
                # is pure cost and changes no resolution evidence.
                "--no-compile",
                "--disable-pip-version-check",
                "--no-input",
                "--only-binary=:all:",
                *(f"--no-binary={name}" for name in source_builds),
                "--index-url",
                PUBLIC_INDEX,
                "--report",
                str(report_path),
                target,
            ],
            env=env,
            cwd=home,
            check=True,
            timeout=600,
        )
        # Do not start Python in the populated venv: installed .pth files must
        # not execute. Validate the report in the separate checker interpreter.
        report = json.loads(report_path.read_text())
        validate_report(report, wheel, root, profile, source_builds=source_builds)
        return {"profile": profile, "report": report}

    # Every profile resolves in its own disposable home and venv, so the proofs
    # are independent; run them concurrently. map() keeps the declared profile
    # order, and the first failure still fails the whole proof.
    with ThreadPoolExecutor(max_workers=max(1, min(PROFILE_WORKERS, len(selected)))) as pool:
        return list(pool.map(prove, selected))


def wheel_set(directory: Path) -> list[Path]:
    files = sorted(directory.iterdir())
    require(bool(files), "no wheels to validate")
    require(
        all(path.is_file() and not path.is_symlink() and path.suffix == ".whl" for path in files),
        "release directory must contain only regular wheels; sdists need separate proof",
    )
    return files


def interpreter() -> dict:
    return {
        "implementation": platform.python_implementation(),
        "version": platform.python_version(),
        "platform": sys.platform,
        "machine": platform.machine(),
    }


def observed_context() -> dict:
    return {
        "interpreter": interpreter(),
        "environment": default_environment(),
        "tags": [str(tag) for tag in sys_tags()],
    }


def check(directory: Path, receipt: Path, raw: str) -> None:
    receipt.unlink(missing_ok=True)
    target = os.environ.get("READINESS_TARGET", "native")
    context = observed_context()
    if target != "native":
        sibling("targets").validate(target, context)
    source_builds = source_build_allowance()
    proof = {
        "schema": 1,
        "target": target,
        "context": context,
        "index": PUBLIC_INDEX,
        "scope": "all-runtime-dependencies",
        **identity(),
        "interpreter": interpreter(),
        "source_builds": source_builds,
        "wheels": [],
    }
    for wheel in wheel_set(directory):
        root = metadata(wheel)
        require(root["name"] not in source_builds, "the published package itself cannot be a source build")
        selected = profiles(raw, root["provides_extra"])
        original = digest(wheel)
        with tempfile.TemporaryDirectory(prefix="wheel-readiness-") as temp:
            scratch = Path(temp)
            copy = scratch / wheel.name
            shutil.copyfile(wheel, copy)
            require(digest(copy) == original, "wheel changed while copying")
            evidence = resolve(copy, root, selected, scratch, source_builds)
        require(digest(wheel) == original, "wheel changed during readiness check")
        proof["wheels"].append(
            {"file": wheel.name, "sha256": original, "metadata": root, "profiles": selected, "evidence": evidence}
        )
    require(identity()["source_commit"] == proof["source_commit"], "source changed")
    require(
        len({(item["metadata"]["name"], item["metadata"]["version"]) for item in proof["wheels"]}) == 1,
        "publication must have one package identity",
    )
    receipt.write_text(json.dumps(proof, indent=2) + "\n")


def verify(directory: Path, receipt: Path, raw: str, evidence: Path = Path("source-evidence")) -> None:
    proof = json.loads(receipt.read_text())
    if proof.get("schema") == 2:
        sibling("bundle").verify_snapshot(directory, proof, raw, evidence)
        return
    require(proof["schema"] == 1 and proof["scope"] == "all-runtime-dependencies", "invalid proof scope")
    require(proof["index"] == PUBLIC_INDEX, "invalid proof index")
    require(proof["interpreter"] == interpreter(), "proof interpreter changed")
    for key, value in identity().items():
        require(proof[key] == value, "proof source/contract identity mismatch")
    files = wheel_set(directory)
    require([path.name for path in files] == [item["file"] for item in proof["wheels"]], "wheel set changed")
    require(proof["context"] == observed_context(), "proof target context changed")
    source_builds = source_build_allowance()
    require(proof.get("source_builds", []) == source_builds, "source-build allowance changed")
    for path, item in zip(files, proof["wheels"], strict=True):
        verify_item(path, item, raw, proof["context"], source_builds)


def verify_item(path: Path, item: dict, raw: str, context: dict, source_builds: Sequence[str] = ()) -> None:
    require(digest(path) == item["sha256"], "wheel bytes changed")
    actual = metadata(path, context)
    require(item["metadata"] == actual, "proof wheel metadata changed")
    require(profiles(raw, actual["provides_extra"]) == item["profiles"], "profiles changed")
    require([entry["profile"] for entry in item["evidence"]] == item["profiles"], "profile proof missing")
    for entry in item["evidence"]:
        report = entry["report"]
        candidates = [
            candidate
            for candidate in report["install"]
            if canonicalize_name(candidate["metadata"]["name"]) == actual["name"]
        ]
        require(len(candidates) == 1, "missing root evidence")
        uri = candidates[0]["download_info"]["url"]
        root_url = urlsplit(uri)
        require(root_url.scheme == "file", "root proof must refer to a local wheel")
        require(Path(unquote(root_url.path)).name == path.name, "proof wheel filename changed")
        validate_report(report, path, actual, entry["profile"], digest(path), context, uri, source_builds)


def publication_version(receipt: Path) -> str:
    proof = json.loads(receipt.read_text())
    groups = proof["targets"].values() if proof["schema"] == 2 else (proof,)
    identities = {
        (item["metadata"]["name"], item["metadata"]["version"]) for group in groups for item in group["wheels"]
    }
    require(len(identities) == 1, "publication must have one package identity")
    _, version = identities.pop()
    return str(Version(version))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("check", "verify", "aggregate", "source"))
    parser.add_argument("--directory", type=Path, default=Path("dist"))
    parser.add_argument("--receipt", type=Path, default=Path("release-readiness.json"))
    parser.add_argument("--release-version")
    parser.add_argument("--receipts", type=Path, default=Path("target-receipts"))
    parser.add_argument("--source-evidence", type=Path, default=Path("source-evidence"))
    args = parser.parse_args()
    try:
        raw = os.environ.get("RUNTIME_PROFILES", "[]")
        directory, receipt = args.directory.resolve(), args.receipt.resolve()
        if args.phase == "check":
            check(directory, receipt, raw)
        elif args.phase == "verify":
            verify(directory, receipt, raw, args.source_evidence.resolve())
            require(args.release_version == publication_version(receipt), "release version disagrees with wheel proof")
        elif args.phase == "aggregate":
            sibling("bundle").aggregate(
                directory, args.receipts.resolve(), receipt, raw, args.source_evidence.resolve()
            )
        else:
            sibling("source").check(sys.modules[__name__], directory, receipt, raw, args.source_evidence.resolve())
        if args.phase in {"check", "aggregate"}:
            version = publication_version(receipt)
            with Path(os.environ["GITHUB_ENV"]).open("a", encoding="utf-8") as stream:
                stream.write(f"BUILD_VERSION={version}\n")

    except (ValueError, KeyError, OSError, subprocess.SubprocessError, zipfile.BadZipFile) as error:
        print(f"Release readiness blocked: {error}", file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
