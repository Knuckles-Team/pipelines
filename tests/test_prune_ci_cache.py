"""The runner cache pruner keeps a cache root inside its bound (PIPE-RELEASE-R007.19)."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "prune_ci_cache.sh"
MIB = 1024 * 1024


def _entry(root: Path, name: str, age_minutes: int, size: int = MIB) -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\0" * size)
    stamp = time.time() - age_minutes * 60
    os.utime(path, (stamp, stamp))
    return path


def _prune(root: Path, **settings: str) -> subprocess.CompletedProcess[str]:
    env = {"PATH": os.environ["PATH"], **settings}
    return subprocess.run(["bash", str(SCRIPT), str(root)], env=env, capture_output=True, text=True, check=False)


@pytest.mark.spec("PIPE-RELEASE-R007.19")
def test_prunes_oldest_entries_until_the_root_fits(tmp_path: Path) -> None:
    oldest = _entry(tmp_path, "uv/oldest", 3000)
    older = _entry(tmp_path, "pre-commit/older", 2000)
    newest = _entry(tmp_path, "uv/newest", 1000)
    # The bound is whole gigabytes, so make the root exceed one with sparse accounting avoided:
    # three one-MiB entries are within 1 GB, hence nothing is removed.
    assert _prune(tmp_path, CI_CACHE_MAX_GB="1").returncode == 0
    assert oldest.exists() and older.exists() and newest.exists()
    result = _prune(tmp_path, CI_CACHE_MAX_GB="0")
    assert result.returncode == 0
    assert not oldest.exists() and not older.exists() and not newest.exists()
    assert result.stdout.index("oldest") < result.stdout.index("older") < result.stdout.index("newest")


@pytest.mark.spec("PIPE-RELEASE-R007.19")
def test_a_recent_entry_is_never_removed(tmp_path: Path) -> None:
    old = _entry(tmp_path, "uv/old", 3000)
    recent = _entry(tmp_path, "uv/recent", 5)
    result = _prune(tmp_path, CI_CACHE_MAX_GB="0")
    assert result.returncode == 0
    assert not old.exists() and recent.exists()
    assert "::warning::" in result.stdout


@pytest.mark.spec("PIPE-RELEASE-R007.19")
def test_default_bound_is_a_quarter_of_the_filesystem(tmp_path: Path) -> None:
    _entry(tmp_path, "uv/old", 3000)
    result = _prune(tmp_path)
    assert result.returncode == 0
    total_mib = os.statvfs(tmp_path).f_blocks * os.statvfs(tmp_path).f_frsize // MIB
    bound = int(result.stdout.split("bound ")[1].split(" MiB")[0])
    assert abs(bound - total_mib // 4) <= 2


@pytest.mark.spec("PIPE-RELEASE-R007.19")
def test_a_bound_that_is_not_a_whole_number_is_refused(tmp_path: Path) -> None:
    assert _prune(tmp_path, CI_CACHE_MAX_GB="a lot").returncode == 64
