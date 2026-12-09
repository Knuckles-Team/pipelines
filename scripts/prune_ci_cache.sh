#!/usr/bin/env bash
# Keep a runner's persistent cache root (CI_CACHE_ROOT) within a size bound (PIPE-RELEASE-R007.19).
# Usage: prune_ci_cache.sh ROOT
# The bound is CI_CACHE_MAX_GB; when unset it is a quarter of the filesystem that holds ROOT.
# Every direct child of each top-level cache directory is an entry; entries are removed
# least-recently-modified first until the root fits. An entry modified in the last
# CI_CACHE_KEEP_MINUTES (default 120) is never removed, so a running job keeps its cache.
# One flock serialises concurrent jobs on a host.
set -euo pipefail

root="${1:?usage: prune_ci_cache.sh ROOT}"
[[ -d "$root" && -w "$root" ]] || { echo "prune: $root is not a writable directory" >&2; exit 64; }
keep_minutes="${CI_CACHE_KEEP_MINUTES:-120}"
if [[ -n "${CI_CACHE_MAX_GB:-}" ]]; then
  [[ "$CI_CACHE_MAX_GB" =~ ^[0-9]+$ ]] || { echo "prune: CI_CACHE_MAX_GB must be a whole number" >&2; exit 64; }
  max_kb=$((CI_CACHE_MAX_GB * 1024 * 1024))
else
  max_kb=$(($(df -Pk "$root" | awk 'NR==2 {print $2}') / 4))
fi

exec 9>"$root/.prune.lock"
flock 9
used_kb() { du -sk --exclude=.prune.lock "$root" | cut -f1; }
used=$(used_kb)
echo "prune: $root uses $((used / 1024)) MiB, bound $((max_kb / 1024)) MiB"
[[ "$used" -le "$max_kb" ]] && exit 0

now=$(date +%s)
while IFS=$'\t' read -r mtime path; do
  [[ "$used" -le "$max_kb" ]] && break
  (( now - mtime < keep_minutes * 60 )) && continue
  size=$(du -sk "$path" | cut -f1)
  rm -rf -- "$path"
  used=$((used - size))
  echo "prune: removed ${path#"$root"/} ($((size / 1024)) MiB)"
done < <(find "$root" -mindepth 2 -maxdepth 2 ! -name '.*' -printf '%T@\t%p\n' | sed 's/\.[0-9]*\t/\t/' | sort -n)
used=$(used_kb)
if [[ "$used" -gt "$max_kb" ]]; then
  echo "::warning::prune: $root still uses $((used / 1024)) MiB, above the $((max_kb / 1024)) MiB bound (entries newer than ${keep_minutes} minutes are kept)"
fi
