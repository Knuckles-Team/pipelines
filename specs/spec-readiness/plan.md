# PIPE-READINESS — Implementation plan

Governing spec: [spec.md](spec.md). Rows: [requirements.md](requirements.md).

## Summary

One module, `pipelines_hooks/specs/readiness.py`, reads the files of one spec directory and returns findings that start with a stable hook ID. `standard.check_spec` calls it and tags each finding blocking or advisory by the touched-spec rule. It reuses `leaf_row_texts` for the active non-rollup rows and `narrative.is_touched` for the scope.

## Technical Context

- **Language/Version**: Python 3.14 (floor 3.12)
- **Primary Dependencies**: standard library only
- **Storage**: N/A
- **Testing**: pytest, `tests/test_spec_readiness.py`, fixture spec directories in `tmp_path`
- **Target Platform**: the pre-push and CI hook runners
- **Project Type**: library (hook)
- **Performance Goals**: under 50 ms per spec directory; text reads only
- **Constraints**: no baseline, no suppression, no network
- **Scale/Scope**: every spec directory of every repository

## Constitution Check

- Gates are deterministic and structural: pass, the checks match strings and tables only.
- No ratchet: pass, a touched directory must conform and the count of the rest prints.
- One owner per capability: pass, see Why a new spec.

## Project Structure

```text
pipelines_hooks/specs/readiness.py        new: the checks
pipelines_hooks/specs/standard.py         existing: calls the checks, tags findings, prints the count
pipelines_hooks/specs/artifacts.py        existing: research.md is allowed without unknowns
reference/spec-standard.md                existing: section "Spec readiness"
templates/spec/research.md                new: the skeleton
tests/test_spec_readiness.py              new: bound tests
```

## Phase 0: Research

The unknowns and their decisions are in [research.md](research.md).

## Phase 1: Design

The gate output is `spec-standard: specs/<dir>: <HOOK-ID> <subject> <file>: <message>`. A section is a `## ` heading in `research.md` or `test-spec.md`; the matrix is the table under `## Failure modes`. The staged rule is a date constant, `READINESS_BLOCKING_FROM`, with an environment override that enforces earlier; after the date a touched directory blocks. The per-repository count prints on every run.

### Design answers

- **Owner:** `pipelines_hooks/specs/readiness.py` owns the checks; `standard.py` owns the call, the tagging and the count.
- **Cohesion:** each check reads one section or table and returns findings of one hook ID family; none writes.
- **Dependency direction:** `standard.py` depends on `readiness.py`, which depends on `analysis_rows.py` and `narrative.py`; nothing in `core/` depends on it.
- **Interface depth:** one public function, `check_readiness(spec_dir)`, returning a list of strings.
- **Special cases:** a rollup parent and a retired row are exempt because `leaf_row_texts` omits them.
- **State:** none stored; every finding is recomputed from the files.
- **Environment:** the staged date is a constant and `PIPELINES_READINESS_BLOCKING=1` enforces earlier; no other variable is read.

## Phase 2: Task approach

One task per row, producer first: the module and its tests, then the call and the count, then the skeleton and the standard text.

## Complexity Tracking

none

## Build contract

`uv run --frozen python -m pytest -q tests/test_spec_readiness.py tests/test_spec_artifacts.py` and the pre-commit and pre-push hook stages.

## Production caller chain

The hook `spec-standard` (`.pre-commit-hooks.yaml:526`) runs `pipelines-hook spec-standard`; `main` (`pipelines_hooks/specs/standard.py:258`) calls `check_spec`, which calls `check_readiness`. No path is deleted.

## Cross-repo seams

none
