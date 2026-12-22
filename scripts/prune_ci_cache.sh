#!/usr/bin/env bash
# Keep a runner's persistent cache root (CI_CACHE_ROOT) within a size bound (PIPE-RELEASE-R007.19).
# Usage: prune_ci_cache.sh ROOT
# The bound is CI_CACHE_MAX_GB; when unset it is a quarter of the filesystem that holds ROOT.
# Every direct child of each top-level cache directory is an entry; entries are removed
# least-recently-modified first until the root fits. An entry modified in the last
# CI_CACHE_KEEP_MINUTES (default 120) is never removed, so a running job keeps its cache.
# Tidying never decides about the job it runs in: when another job on the host is already
# tidying, or after CI_CACHE_PRUNE_SECONDS (default 60), it stops with a notice and exit 0.
# Measuring a large root can take longer than that, so a runner host also needs its own regular
# cleanup of the root outside any job.
# An entry leaves its place in one rename before it is deleted, so a stop never leaves half of one.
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

limit="${CI_CACHE_PRUNE_SECONDS:-60}"
if [[ -z "${PRUNE_CHILD:-}" ]]; then
  status=0
  PRUNE_CHILD=1 timeout -k 5 "$limit" bash "$0" "$root" || status=$?
  if [[ "$status" -eq 124 || "$status" -eq 137 ]]; then
    echo "::notice::prune: stopped after ${limit} s, $root is not tidied; a later job tries again"
    exit 0
  fi
  exit "$status"
fi

exec 9>"$root/.prune.lock"
flock -n 9 || { echo "::notice::prune: another job is tidying $root, nothing to do"; exit 0; }
leaving="$root/.leaving"
rm -rf -- "$leaving"
used_kb() { du -sk --exclude=.prune.lock "$root" | cut -f1; }
used=$(used_kb)
echo "prune: $root uses $((used / 1024)) MiB, bound $((max_kb / 1024)) MiB"
[[ "$used" -le "$max_kb" ]] && exit 0

now=$(date +%s)
while IFS=$'\t' read -r mtime path; do
  [[ "$used" -le "$max_kb" ]] && break
  (( now - mtime < keep_minutes * 60 )) && continue
  size=$(du -sk "$path" | cut -f1)
  mv -- "$path" "$leaving"
  rm -rf -- "$leaving"
  used=$((used - size))
  echo "prune: removed ${path#"$root"/} ($((size / 1024)) MiB)"
done < <(find "$root" -mindepth 2 -maxdepth 2 ! -name '.*' -printf '%T@\t%p\n' | sed 's/\.[0-9]*\t/\t/' | sort -n)
used=$(used_kb)
if [[ "$used" -gt "$max_kb" ]]; then
  echo "::warning::prune: $root still uses $((used / 1024)) MiB, above the $((max_kb / 1024)) MiB bound (entries newer than ${keep_minutes} minutes are kept)"
fi
