"""The packages scion-sdk declares once, and the extra that carries each.

PIPE-GATES-R109 refuses a repository that declares one of these itself
(``DEP_NOT_CENTRALIZED``). ``SDK_EXTRAS`` mirrors ``[project.optional-dependencies]``
of scion-sdk and ``SDK_BASE`` mirrors its ``[project].dependencies``; a package
sits in exactly one extra. The scheduled audit (``scripts/dependency_audit.py``)
reports ``DEP_EXTRAS_STALE`` when this table and the published scion-sdk differ,
so the change that adds an SDK extra updates this file in the same train.
``installed_extras`` derives the same table from an installed scion-sdk; ``sdk-conformance``
prefers it, so a consumer sees the extras of the release it resolved.
"""

from __future__ import annotations

import re
from importlib import metadata

#: Normalized package name -> the scion-sdk extra that carries it.
SDK_EXTRAS: dict[str, str] = {
    "fasta2a": "a2a",
    "pydantic-ai-harness": "agents",
    "pydantic-ai-slim": "agents",
    "pydantic-graph": "agents",
    "joserfc": "auth",
    "pyjwt": "auth",
    "playwright": "browser",
    "numpy": "dataframes",
    "pandas": "dataframes",
    "polars": "dataframes",
    "pyarrow": "dataprep",
    "oracledb": "db",
    "psycopg": "db",
    "pymongo": "db",
    "pymysql": "db",
    "mkdocs": "docs",
    "mkdocs-material": "docs",
    "feedparser": "feeds",
    "pyfuse3": "fuse",
    "networkx": "graph",
    "pyoxigraph": "graph",
    "tree-sitter": "graph",
    "gql": "graphql",
    "graphql-core": "graphql",
    "rdflib": "integrity",
    "mypy": "lint",
    "pre-commit": "lint",
    "ruff": "lint",
    "types-pyyaml": "lint",
    "types-requests": "lint",
    "ccxt": "market",
    "yfinance": "market",
    "fastmcp": "mcp",
    "mcp": "mcp",
    "faster-whisper": "media",
    "yt-dlp": "media",
    "pyodbc": "mssql",
    "langfuse": "observability",
    "build": "release",
    "bump2version": "release",
    "keepachangelog": "release",
    "packaging": "release",
    "setuptools": "release",
    "requests": "requests",
    "fastapi": "server",
    "python-multipart": "server",
    "starlette": "server",
    "uvicorn": "server",
    "azure-storage-blob": "storage-azure",
    "google-cloud-storage": "storage-gcs",
    "boto3": "storage-s3",
    "websockets": "stream",
    "keyring": "system",
    "msgpack": "system",
    "platformdirs": "system",
    "psutil": "system",
    "python-dotenv": "system",
    "pywin32": "system",
    "pyte": "terminal",
    "pytest": "testing",
    "pytest-asyncio": "testing",
    "pytest-cov": "testing",
    "pytest-env": "testing",
    "pytest-timeout": "testing",
    "pytest-xdist": "testing",
    "pytest-randomly": "testing-randomized",
    "pytest-repeat": "testing-randomized",
    "jsonschema": "validation",
    "regex": "validation",
    "rfc3339-validator": "validation",
    "rfc3986-validator": "validation",
    "qdrant-client": "vector",
    "chromadb": "vector-chroma",
    "llama-index-vector-stores-chroma": "vector-chroma",
    "ebooklib": "workspace",
    "lxml": "workspace",
    "markdownify": "workspace",
    "pypdf": "workspace",
    "python-docx": "workspace",
    "python-pptx": "workspace",
}

#: Packages the scion-sdk base install carries: a consumer of scion-sdk gets them with no extra.
SDK_BASE: frozenset[str] = frozenset(
    {
        "anyio",
        "cryptography",
        "defusedxml",
        "httpx",
        "pydantic",
        "pyyaml",
    }
)


def derive(requires_dist: list[str]) -> dict[str, str]:
    """Package -> extra from the ``Requires-Dist`` lines of a published scion-sdk.

    A line ``name>=1; extra == 'testing'`` puts ``name`` in ``testing``; a self reference
    (``scion-sdk[server]``) is not a package. The first extra that names a package wins.
    """
    found: dict[str, str] = {}
    for line in requires_dist:
        match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)[^;]*;.*extra\s*==\s*['\"]([A-Za-z0-9._-]+)['\"]", line)
        if match and re.sub(r"[-_.]+", "-", match.group(1)).lower() != "scion-sdk":
            found.setdefault(re.sub(r"[-_.]+", "-", match.group(1)).lower(), match.group(2))
    return found


def installed_extras() -> dict[str, str] | None:
    """The table of the scion-sdk installed in this environment, ``None`` when it is not installed."""
    try:
        return derive(metadata.requires("scion-sdk") or []) or None
    except metadata.PackageNotFoundError:
        return None
